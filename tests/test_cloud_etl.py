"""Tests for the cloud ETL job (cloud/etl_job.py).

Run offline: the pipeline on the synthetic corpus, published to a local sink that
writes what would go to Cloud Storage and BigQuery. The Google Cloud sink is
checked against the real client library's job configuration with fake clients,
so nothing here needs a Google Cloud account or network access.
"""

import importlib.util
import json
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent


def _load():
    spec = importlib.util.spec_from_file_location("etl_job", ROOT / "cloud" / "etl_job.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


etl = _load()
pipeline = etl.load_pipeline()


def _jsonl(path):
    return [json.loads(l) for l in Path(path).read_text(encoding="utf-8").splitlines() if l.strip()]


def test_a_passing_run_publishes_files_tables_and_history(tmp_path):
    report, run_dir, rc = pipeline.run_pipeline("synthetic", run_dir=tmp_path / "run", synthetic_n=300)
    sink = etl.LocalSink(tmp_path / "sink")
    out = etl.publish(report, run_dir, sink, "2026-12-08T06:00:00+00:00", "2026-12-08T06:00:05+00:00",
                      log=lambda *a: None)
    assert rc == 0
    gcs = tmp_path / "sink" / "gcs"
    for rel in ("report.md", "report.json", "warehouse.sqlite", "reports/data_statistics.json"):
        assert (gcs / "runs" / report["run_id"] / rel).exists()
        assert (gcs / "latest" / rel).exists()
    bq = tmp_path / "sink" / "bigquery"
    raw = _jsonl(bq / "raw_records.jsonl")
    assert len(raw) == report["summary"]["records_ingested"] == out["tables"]["raw_records"]
    [run] = _jsonl(bq / "etl_runs.jsonl")
    assert run["passed"] is True and run["failed_stage"] is None
    assert run["records_kept"] == report["summary"]["records_kept"]
    assert [s["stage"] for s in _jsonl(bq / "etl_stage_runs.jsonl")] == \
        ["transform", "load", "query", "monitor"]
    schema = json.loads((bq / "raw_records.schema.json").read_text())
    assert {"name": "seq", "type": "INT64"} in schema


def test_a_failed_run_is_recorded_but_keeps_the_last_good_tables(tmp_path):
    sink = etl.LocalSink(tmp_path / "sink")
    good, good_dir, _ = pipeline.run_pipeline("synthetic", run_dir=tmp_path / "good", synthetic_n=300)
    etl.publish(good, good_dir, sink, "t0", "t1", log=lambda *a: None)
    bad, bad_dir, rc = pipeline.run_pipeline("synthetic", run_dir=tmp_path / "bad", synthetic_n=300,
                                             inject_leak=2)
    out = etl.publish(bad, bad_dir, sink, "t2", "t3", log=lambda *a: None)
    assert rc == 3 and out["tables"] == {}
    bq = tmp_path / "sink" / "bigquery"
    runs = _jsonl(bq / "etl_runs.jsonl")
    assert [r["passed"] for r in runs] == [True, False]          # history is appended
    assert runs[1]["failed_stage"] == "transform"
    assert len(_jsonl(bq / "raw_records.jsonl")) == good["summary"]["records_ingested"]
    assert not (tmp_path / "sink" / "gcs" / "latest" / "logs" / "01_transform.log").read_text() \
        .count("inject-leak")                                     # latest/ still the good run
    assert (tmp_path / "sink" / "gcs" / "runs" / bad["run_id"] / "logs").is_dir()


def test_sqlite_types_map_to_bigquery_types(tmp_path):
    import sqlite3
    db = tmp_path / "w.sqlite"
    con = sqlite3.connect(str(db))
    con.execute("CREATE TABLE attrition (run_id TEXT, removed INTEGER, pct_removed REAL)")
    con.execute("INSERT INTO attrition VALUES ('r', 3, 0.5)")
    con.commit(); con.close()
    schema, rows = etl.sqlite_tables(db)["attrition"]
    assert schema == [("run_id", "STRING"), ("removed", "INT64"), ("pct_removed", "FLOAT64")]
    assert rows == [{"run_id": "r", "removed": 3, "pct_removed": 0.5}]


def test_gcp_sink_uses_the_bigquery_and_storage_clients_correctly():
    bigquery = pytest.importorskip("google.cloud.bigquery")
    calls = {}

    class FakeJob:
        def result(self):
            calls["waited"] = True

    class FakeBQ:
        def load_table_from_json(self, rows, table, job_config):
            calls.update(rows=rows, table=table, config=job_config)
            return FakeJob()

    class FakeBlob:
        def __init__(self, name):
            calls["blob"] = name

        def upload_from_filename(self, path):
            calls["uploaded"] = path

    class FakeBucket:
        def blob(self, name):
            return FakeBlob(name)

    sink = etl.GcpSink.__new__(etl.GcpSink)
    sink.bq_module, sink.bq, sink.bucket, sink.dataset = bigquery, FakeBQ(), FakeBucket(), "proj.lrcs"
    sink.load("etl_runs", etl.ETL_RUNS_SCHEMA, [{"run_id": "r"}], append=True)
    assert calls["table"] == "proj.lrcs.etl_runs" and calls["waited"]
    assert calls["config"].write_disposition == bigquery.WriteDisposition.WRITE_APPEND
    assert [f.field_type for f in calls["config"].schema][:3] == ["STRING", "TIMESTAMP", "TIMESTAMP"]
    sink.load("raw_records", [("seq", "INT64")], [], append=False)
    assert calls["config"].write_disposition == bigquery.WriteDisposition.WRITE_TRUNCATE
    sink.upload("/tmp/x", "runs/r/report.md")
    assert calls["blob"] == "runs/r/report.md" and calls["uploaded"] == "/tmp/x"


def test_cloud_job_without_a_bucket_says_what_to_do(monkeypatch):
    monkeypatch.delenv("BUCKET", raising=False)
    with pytest.raises(SystemExit, match="BUCKET is not set"):
        etl.make_sink(None)


def test_deploy_files_are_consistent():
    deploy = (ROOT / "deploy" / "gcp" / "deploy.sh").read_text()
    views = (ROOT / "deploy" / "gcp" / "views.sql").read_text()
    docker = (ROOT / "Dockerfile").read_text()
    assert 'ENTRYPOINT ["python", "cloud/etl_job.py"]' in docker
    for env in ("BUCKET=", "BQ_DATASET=", "GIT_COMMIT="):
        assert env in deploy
    # every table the views read is one the job writes
    written = set(etl.STAGE_TABLES) | {"etl_runs", "etl_stage_runs"}
    import re
    read = set(re.findall(r"PROJECT_ID\.DATASET\.(\w+)`", views)) - {
        v for v in re.findall(r"VIEW `PROJECT_ID\.DATASET\.(\w+)`", views)}
    assert read <= written, read - written


# ------------------------------------------------------------------------- AWS
def _moto_bucket(monkeypatch):
    moto = pytest.importorskip("moto")
    boto3 = pytest.importorskip("boto3")
    for k, v in {"AWS_ACCESS_KEY_ID": "x", "AWS_SECRET_ACCESS_KEY": "x",
                 "AWS_DEFAULT_REGION": "us-west-2"}.items():
        monkeypatch.setenv(k, v)
    mock = moto.mock_aws()
    mock.start()
    s3 = boto3.client("s3", region_name="us-west-2")
    s3.create_bucket(Bucket="lrcs-test",
                     CreateBucketConfiguration={"LocationConstraint": "us-west-2"})
    return mock, s3


def test_s3_sink_lays_out_files_and_tables_for_athena(tmp_path, monkeypatch):
    mock, s3 = _moto_bucket(monkeypatch)
    try:
        report, run_dir, _ = pipeline.run_pipeline("synthetic", run_dir=tmp_path / "run", synthetic_n=300)
        etl.publish(report, run_dir, etl.S3Sink("lrcs-test", client=s3), "t0", "t1", log=lambda *a: None)
        keys = {o["Key"] for o in s3.list_objects_v2(Bucket="lrcs-test", MaxKeys=1000)["Contents"]}
        assert "runs/{}/report.md".format(report["run_id"]) in keys and "latest/report.md" in keys
        assert "warehouse/raw_records/data.json" in keys            # replaced each run
        assert "warehouse/etl_runs/{}.json".format(report["run_id"]) in keys   # appended per run
        assert "warehouse/_schemas/raw_records.json" in keys
        body = s3.get_object(Bucket="lrcs-test", Key="warehouse/raw_records/data.json")["Body"].read()
        assert len(body.decode().splitlines()) == report["summary"]["records_ingested"]
    finally:
        mock.stop()


def test_lambda_package_runs_from_a_read_only_copy(tmp_path, monkeypatch):
    mock, s3 = _moto_bucket(monkeypatch)
    try:
        spec = importlib.util.spec_from_file_location("package", ROOT / "deploy" / "aws" / "package.py")
        pkg = importlib.util.module_from_spec(spec); spec.loader.exec_module(pkg)
        n, _ = pkg.build(tmp_path / "lambda.zip")
        import zipfile
        task = tmp_path / "task"
        zipfile.ZipFile(tmp_path / "lambda.zip").extractall(task)
        for p in task.rglob("*"):
            p.chmod(0o555 if p.is_dir() else 0o444)              # /var/task is read-only
        monkeypatch.setenv("S3_BUCKET", "lrcs-test")
        monkeypatch.setenv("ETL_MODE", "synthetic")
        monkeypatch.setenv("ETL_WORKDIR", str(tmp_path / "work"))
        monkeypatch.chdir(tmp_path)
        lspec = importlib.util.spec_from_file_location("aws_lambda", task / "cloud" / "aws_lambda.py")
        lam = importlib.util.module_from_spec(lspec); lspec.loader.exec_module(lam)
        assert lam.handler({}, None)["status"] == "passed"
        keys = {o["Key"] for o in s3.list_objects_v2(Bucket="lrcs-test", MaxKeys=1000)["Contents"]}
        assert "warehouse/etl_runs/" in "".join(sorted(keys))
    finally:
        for p in (tmp_path / "task").rglob("*"):
            p.chmod(0o755 if p.is_dir() else 0o644)
        mock.stop()


def test_athena_statements_cover_every_table_and_view(tmp_path):
    spec = importlib.util.spec_from_file_location("athena", ROOT / "deploy" / "aws" / "athena.py")
    ath = importlib.util.module_from_spec(spec); spec.loader.exec_module(ath)
    schemas = tmp_path / "schemas"; schemas.mkdir()
    for t in list(etl.STAGE_TABLES) + ["etl_runs", "etl_stage_runs"]:
        (schemas / "{}.json".format(t)).write_text(json.dumps([{"name": "run_id", "type": "STRING"},
                                                               {"name": "passed", "type": "BOOL"}]))
    stmts = ath.statements(schemas, "lrcs-test", "lrcs")
    creates = [s for s in stmts if s.startswith("CREATE EXTERNAL TABLE")]
    views = [s for s in stmts if s.startswith("CREATE OR REPLACE VIEW")]
    assert len(creates) == 10 and len(views) == 6
    assert "LOCATION 's3://lrcs-test/warehouse/etl_runs/'" in "\n".join(creates)
    assert "`passed` boolean" in creates[0]
    assert all("DATABASE" not in v for v in views)
