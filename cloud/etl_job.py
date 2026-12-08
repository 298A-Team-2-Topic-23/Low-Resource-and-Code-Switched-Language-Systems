#!/usr/bin/env python3
"""
The automated ETL job that runs in the cloud: Google Cloud (Cloud Run, below) or
AWS (Lambda, through cloud/aws_lambda.py, publishing to S3 for Athena).

Cloud Scheduler starts this as a Cloud Run job every night. It runs the whole
data pipeline (scripts/pipeline.py: extract, validate, transform with the leakage
gate, verify, prepare, load, query, monitor) on HinGE fetched from Hugging Face,
then publishes the run:

  Cloud Storage  gs://$BUCKET/runs/<run id>/   the raw corpus, run report, statistics,
                                               manifests, evaluation files and the
                                               SQLite warehouse
                 gs://$BUCKET/latest/          the same files for the newest run
  BigQuery       $BQ_DATASET.<stage tables>    raw, preprocessed, transformed and
                                               prepared records, attrition, code-mixing
                                               summary: replaced by each passing run
                 $BQ_DATASET.etl_runs          one row per run, appended: when, passed
                                               or failed, at which stage, how long
                 $BQ_DATASET.etl_stage_runs    one row per stage per run, appended

A failed run is still published, with its logs and its etl_runs row, but the
stage tables keep the last good run's data. The job exits with the failing
stage's code, so Cloud Run marks the execution failed and it shows in the
console and in Cloud Logging.

Run locally, without Google Cloud, to check what would be published:

  python cloud/etl_job.py --sink local:out/cloud_sink              # real HinGE
  python cloud/etl_job.py --sink local:out/cloud_sink --synthetic   # offline

In Cloud Run the sink is configured from the environment: BUCKET and
BQ_DATASET (and GOOGLE_CLOUD_PROJECT, which Cloud Run sets).
"""

import argparse
import importlib.util
import json
import os
import sqlite3
import sys
from datetime import datetime, timezone
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent

# What a run publishes to Cloud Storage, relative to the run folder or the repository.
RUN_FILES = ("report.md", "report.json", "pipeline_monitor.json", "warehouse.sqlite",
             "reports/data_statistics.json", "reports/raw_validation.json",
             "manifests/hinge_split_manifest.json", "sft/test_references.jsonl",
             "sft/manifest.json")
CORPUS = "data/raw/hinge.csv"

# Warehouse tables loaded into BigQuery. They describe one corpus snapshot, so each
# passing run replaces them; the run history is appended in etl_runs instead.
STAGE_TABLES = ("pipeline_runs", "raw_records", "preprocessed_records", "transformed_records",
                "prepared_records", "attrition", "code_mixing_summary", "references_per_source")
SQLITE_TO_BQ = {"INTEGER": "INT64", "REAL": "FLOAT64", "TEXT": "STRING"}

ETL_RUNS_SCHEMA = [("run_id", "STRING"), ("started_at", "TIMESTAMP"), ("finished_at", "TIMESTAMP"),
                   ("mode", "STRING"), ("passed", "BOOL"), ("failed_stage", "STRING"),
                   ("total_seconds", "FLOAT64"), ("git_commit", "STRING"),
                   ("records_ingested", "INT64"), ("records_kept", "INT64"),
                   ("train", "INT64"), ("dev", "INT64"), ("test", "INT64"),
                   ("leakage_gate_passed", "BOOL"), ("gcs_prefix", "STRING")]
ETL_STAGE_SCHEMA = [("run_id", "STRING"), ("stage_order", "INT64"), ("stage", "STRING"),
                    ("status", "STRING"), ("seconds", "FLOAT64"), ("detail", "STRING")]


def load_pipeline():
    spec = importlib.util.spec_from_file_location("pipeline", REPO_ROOT / "scripts" / "pipeline.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


# ---------------------------------------------------------------------- tables
def sqlite_tables(db_path):
    """{table: (schema [(column, BigQuery type)], rows [dict])} for the stage tables."""
    con = sqlite3.connect(str(db_path))
    con.row_factory = sqlite3.Row
    out = {}
    for table in STAGE_TABLES:
        cols = con.execute('PRAGMA table_info("{}")'.format(table)).fetchall()
        if not cols:
            continue
        schema = [(c["name"], SQLITE_TO_BQ.get(c["type"].upper(), "STRING")) for c in cols]
        rows = [dict(r) for r in con.execute('SELECT * FROM "{}"'.format(table))]
        out[table] = (schema, rows)
    con.close()
    return out


def run_rows(report, started, finished, gcs_prefix):
    s = report["summary"]
    splits = s.get("splits") or {}
    run = {"run_id": report["run_id"], "started_at": started, "finished_at": finished,
           "mode": report["mode"], "passed": bool(report["passed"]),
           "failed_stage": report["failed_stage"], "total_seconds": report["total_seconds"],
           "git_commit": report["git_commit"], "records_ingested": s.get("records_ingested"),
           "records_kept": s.get("records_kept"), "train": splits.get("train"),
           "dev": splits.get("dev"), "test": splits.get("test"),
           "leakage_gate_passed": s.get("leakage_gate_passed"), "gcs_prefix": gcs_prefix}
    stages = [{"run_id": report["run_id"], "stage_order": i, "stage": st["stage"],
               "status": st["status"], "seconds": st["seconds"], "detail": st["detail"] or None}
              for i, st in enumerate(report["stages"], 1)]
    return run, stages


# ----------------------------------------------------------------------- sinks
class LocalSink:
    """Writes what would be published to a folder: Cloud Storage objects as files,
    BigQuery tables as newline-delimited JSON with a schema file beside each."""

    def __init__(self, root):
        self.root = Path(root)
        self.name = "local:{}".format(self.root)

    def upload(self, src, dest):
        path = self.root / "gcs" / dest
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(Path(src).read_bytes())

    def load(self, table, schema, rows, append):
        d = self.root / "bigquery"
        d.mkdir(parents=True, exist_ok=True)
        data = d / "{}.jsonl".format(table)
        mode = "a" if append else "w"
        with open(data, mode, encoding="utf-8") as fh:
            for r in rows:
                fh.write(json.dumps(r, ensure_ascii=False) + "\n")
        (d / "{}.schema.json".format(table)).write_text(
            json.dumps([{"name": n, "type": t} for n, t in schema], indent=1) + "\n")


class GcpSink:
    """Cloud Storage and BigQuery. Credentials come from the Cloud Run job's service
    account (or, run elsewhere, from Application Default Credentials)."""

    def __init__(self, bucket, dataset, project=None):
        from google.cloud import bigquery, storage
        self.bq_module = bigquery
        self.project = project or os.environ.get("GOOGLE_CLOUD_PROJECT")
        self.bucket = storage.Client(project=self.project).bucket(bucket)
        self.bq = bigquery.Client(project=self.project)
        self.dataset = "{}.{}".format(self.bq.project, dataset)
        self.name = "gs://{} and {}".format(bucket, self.dataset)

    def upload(self, src, dest):
        self.bucket.blob(dest).upload_from_filename(str(src))

    def load(self, table, schema, rows, append):
        bq = self.bq_module
        job = self.bq.load_table_from_json(
            rows, "{}.{}".format(self.dataset, table),
            job_config=bq.LoadJobConfig(
                schema=[bq.SchemaField(n, t) for n, t in schema],
                write_disposition=(bq.WriteDisposition.WRITE_APPEND if append
                                   else bq.WriteDisposition.WRITE_TRUNCATE)))
        job.result()


class S3Sink:
    """Amazon S3, laid out for Athena. Files go under the bucket as for Cloud Storage.
    Each table is a folder of newline-delimited JSON under warehouse/<table>/, which
    an Athena external table reads (deploy/aws/athena.py writes the DDL from the
    schema files saved under warehouse/_schemas/). A replaced table is one object,
    overwritten; an appended table gets one object per run. Credentials come from
    the Lambda function's execution role."""

    def __init__(self, bucket, client=None):
        import boto3
        self.s3 = client or boto3.client("s3")
        self.bucket = bucket
        self.name = "s3://{}".format(bucket)

    def upload(self, src, dest):
        self.s3.upload_file(str(src), self.bucket, dest)

    def load(self, table, schema, rows, append):
        body = "".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows).encode("utf-8")
        key = "warehouse/{}/{}.json".format(table, rows[0]["run_id"] if append and rows else "data")
        self.s3.put_object(Bucket=self.bucket, Key=key, Body=body,
                           ContentType="application/x-ndjson")
        self.s3.put_object(Bucket=self.bucket, Key="warehouse/_schemas/{}.json".format(table),
                           Body=json.dumps([{"name": n, "type": t} for n, t in schema]).encode(),
                           ContentType="application/json")


def make_sink(spec):
    if spec and spec.startswith("local:"):
        return LocalSink(spec[len("local:"):])
    if os.environ.get("S3_BUCKET"):                      # AWS Lambda (deploy/aws/deploy.sh)
        return S3Sink(os.environ["S3_BUCKET"])
    bucket, dataset = os.environ.get("BUCKET"), os.environ.get("BQ_DATASET", "lrcs")
    if not bucket:
        sys.exit("BUCKET is not set. In Cloud Run deploy/gcp/deploy.sh sets it, and in AWS "
                 "Lambda deploy/aws/deploy.sh sets S3_BUCKET; locally, use --sink local:DIR")
    return GcpSink(bucket, dataset)


# ------------------------------------------------------------------------- job
def publish(report, run_dir, sink, started, finished, log=print):
    prefix = "runs/{}".format(report["run_id"])
    files = [(run_dir / f, f) for f in RUN_FILES if (run_dir / f).exists()]
    files += [(p, "logs/" + p.name) for p in sorted((run_dir / "logs").glob("*.log"))]
    files += [(p, "reports/figures/" + p.name)
              for p in sorted((run_dir / "reports" / "figures").glob("*.png"))]
    corpus = REPO_ROOT / CORPUS
    if report["passed"] and corpus.exists():
        files.append((corpus, "raw/hinge.csv"))
    for src, rel in files:
        sink.upload(src, "{}/{}".format(prefix, rel))
        if report["passed"]:
            sink.upload(src, "latest/{}".format(rel))
    log("storage   {} files -> {}/".format(len(files), prefix))

    run, stages = run_rows(report, started, finished, prefix)
    sink.load("etl_runs", ETL_RUNS_SCHEMA, [run], append=True)
    sink.load("etl_stage_runs", ETL_STAGE_SCHEMA, stages, append=True)
    loaded = {}
    if report["passed"]:
        for table, (schema, rows) in sqlite_tables(run_dir / "warehouse.sqlite").items():
            sink.load(table, schema, rows, append=False)
            loaded[table] = len(rows)
        log("warehouse {} tables replaced: {}".format(
            len(loaded), ", ".join("{} ({:,})".format(t, n) for t, n in loaded.items())))
    else:
        log("warehouse run failed at {}: stage tables keep the last good run".format(
            report["failed_stage"]))
    log("warehouse etl_runs +1, etl_stage_runs +{}".format(len(stages)))
    return {"files": len(files), "tables": loaded}


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0],
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--sink", help="local:DIR to write what would be published, instead of "
                                   "Cloud Storage and BigQuery")
    ap.add_argument("--synthetic", action="store_true", help="offline corpus (local checks)")
    ap.add_argument("--input", help="a local corpus CSV instead of fetching HinGE")
    ap.add_argument("--seed", type=int, default=42)
    args = ap.parse_args(argv)

    sink = make_sink(args.sink)
    mode = "synthetic" if args.synthetic else ("csv" if args.input else "hf")
    pipeline = load_pipeline()
    started = datetime.now(timezone.utc).isoformat(timespec="seconds")
    print("ETL job: mode {}, publishing to {}".format(mode, sink.name), flush=True)
    report, run_dir, rc = pipeline.run_pipeline(mode, args.input, args.seed)
    finished = datetime.now(timezone.utc).isoformat(timespec="seconds")
    print("pipeline  {}".format("PASSED" if report["passed"]
                                else "STOPPED at " + report["failed_stage"]), flush=True)
    publish(report, run_dir, sink, started, finished)
    return rc


if __name__ == "__main__":
    sys.exit(main())
