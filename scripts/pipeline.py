#!/usr/bin/env python3
"""
The whole data pipeline, source to warehouse, as one command.

The stages already exist as separate scripts, each with its own tests. This runs
them in order, as one pipeline with one record:

    extract     fetch HinGE at its pinned revision and verify its hash
    validate    check the raw corpus for misaligned or mislabelled rows
    transform   ingest, clean (six filters), split with the leakage gate, statistics
    verify      prove the splits are byte-identical to the committed manifest
    prepare     build the supervision and multi-reference evaluation files
    load        load every stage into the SQLite warehouse
    query       run the warehouse's demonstration queries
    monitor     compare this run with the last committed one and flag drift

Each stage runs as its own process. Its output is written to a log file, and its
status, duration, outputs and SHA-256 hashes are recorded. A stage that fails
stops the pipeline: every stage after it is marked skipped, not run on bad input.
The run ends with a report, report.md and report.json, in its own folder.

Everything goes to out/pipeline/<run id>/, so a run never overwrites the
committed reports/ or manifests. The one shared location is data/processed/hinge/,
which is gitignored and is the path the prepare stage reads.

Usage
-----
  python scripts/pipeline.py                      # real HinGE, from Hugging Face
  python scripts/pipeline.py --input data/raw/hinge.csv
                                                  # a local copy (e.g. converted from HinGE.pkl)
  python scripts/pipeline.py --synthetic          # offline: no network, no corpus
  python scripts/pipeline.py --list               # print the stages and exit

Exit status is 0 when every stage passed, otherwise the exit code of the stage
that failed.
"""

import argparse
import hashlib
import json
import os
import shutil
import sqlite3
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
PY = sys.executable
COMMITTED_MANIFEST = REPO_ROOT / "data" / "processed" / "manifests" / "hinge_split_manifest.json"
COMMITTED_MONITOR = REPO_ROOT / "reports" / "pipeline_monitor.json"
HF_CSV = REPO_ROOT / "data" / "raw" / "hinge" / "HinGE.csv"
PIPELINE_CSV = REPO_ROOT / "data" / "raw" / "hinge.csv"
# The misalignment rate the nightly workflow gates on (.github/workflows/pipeline.yml).
MISALIGNMENT_GATE = "0.05"


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 16), b""):
            h.update(chunk)
    return h.hexdigest()


def rel(path):
    try:
        return str(Path(path).resolve().relative_to(REPO_ROOT))
    except ValueError:
        return str(path)


class Stage:
    def __init__(self, name, purpose, run, outputs=(), modes=("hf", "csv", "synthetic")):
        self.name, self.purpose, self.run, self.outputs, self.modes = (
            name, purpose, run, outputs, modes)


def command(*cmds):
    """A stage that runs one or more commands, stopping at the first failure.

    Arguments are formatted with the run context. An argument that is exactly
    "{name}", where the context holds a list under that name, expands into the
    list's items, so one stage can take different flags in different modes."""
    def expand(cmd, ctx):
        out = []
        for arg in map(str, cmd):
            key = arg[1:-1] if arg.startswith("{") and arg.endswith("}") else None
            if key and isinstance(ctx.get(key), list):
                out.extend(ctx[key])
            else:
                out.append(arg.format(**ctx))
        return out

    def run(ctx, log):
        env = dict(os.environ, PYTHONWARNINGS="ignore", TRANSFORMERS_VERBOSITY="error")
        for cmd in cmds:
            cmd = expand(cmd, ctx)
            log.write("$ {}\n".format(" ".join(cmd)))
            log.flush()
            rc = subprocess.run(cmd, cwd=REPO_ROOT, stdout=log, stderr=subprocess.STDOUT,
                                env=env).returncode
            if rc:
                return rc, "{} exited {}".format(Path(cmd[1]).name, rc)
        return 0, ""
    return run


def pinned_hinge_sha256():
    """The SHA-256 data/raw/MANIFEST.json pins for HinGE, or None."""
    try:
        files = json.loads(RAW_MANIFEST.read_text())["datasets"]["hinge"]["files"]
        return files["hinge/HinGE.csv"]["sha256"]
    except (OSError, KeyError, ValueError):
        return None


def place_csv(ctx, log):
    """extract, second half: put the corpus where the transform stage reads it.

    A local file (--input) is checked against the hash data/raw/MANIFEST.json
    pins for HinGE. If it is that release, it is also put where the validate
    stage reads, so a run from a local copy covers every stage the download
    path does. Any other file still runs through the pipeline, but is not
    validated as HinGE, and the report says so."""
    src = Path(ctx["input"]) if ctx.get("input") else HF_CSV
    if not src.exists():
        return 2, "no corpus at {}".format(rel(src))
    if src.resolve() != PIPELINE_CSV.resolve():
        PIPELINE_CSV.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(src, PIPELINE_CSV)
    digest, pinned = sha256(PIPELINE_CSV), pinned_hinge_sha256()
    ctx["is_pinned_hinge"] = digest == pinned
    log.write("corpus {} sha256 {}\n".format(rel(PIPELINE_CSV), digest))
    log.write("pinned HinGE sha256 {}: {}\n".format(
        pinned, "MATCH, this is the pinned release" if ctx["is_pinned_hinge"]
        else "no match, so the validate stage is skipped"))
    if ctx["is_pinned_hinge"] and HF_CSV.resolve() != PIPELINE_CSV.resolve():
        HF_CSV.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(PIPELINE_CSV, HF_CSV)
    return 0, ""


def only_pinned(stage_run):
    """Run a stage only on the pinned HinGE release; otherwise skip it, saying why."""
    def run(ctx, log):
        if ctx.get("is_pinned_hinge") is False:
            log.write("skipped: the input is not the pinned HinGE release\n")
            return 0, "skipped: input is not the pinned HinGE release"
        return stage_run(ctx, log)
    return run


RAW_MANIFEST = REPO_ROOT / "data" / "raw" / "MANIFEST.json"
_TIMESTAMPS = {"generated", "retrieved"}


def _without_timestamps(node):
    if isinstance(node, dict):
        return {k: _without_timestamps(v) for k, v in node.items() if k not in _TIMESTAMPS}
    if isinstance(node, list):
        return [_without_timestamps(v) for v in node]
    return node


def keep_raw_manifest(fetch):
    """fetch_data.py rewrites data/raw/MANIFEST.json with fresh timestamps even when
    nothing was downloaded differently, which leaves a committed file modified after
    every run. Put the original bytes back when only the timestamps changed; any
    real change (a new hash, size or URL) is kept and shows up in git."""
    def run(ctx, log):
        before = RAW_MANIFEST.read_bytes() if RAW_MANIFEST.exists() else None
        rc, detail = fetch(ctx, log)
        if before is not None and RAW_MANIFEST.exists():
            same = (_without_timestamps(json.loads(before)) ==
                    _without_timestamps(json.loads(RAW_MANIFEST.read_bytes())))
            if same:
                RAW_MANIFEST.write_bytes(before)
                log.write("data/raw/MANIFEST.json: only timestamps changed; restored\n")
            else:
                log.write("data/raw/MANIFEST.json: CONTENT CHANGED -- review before committing\n")
        return rc, detail
    return run


def _then(first, second):
    def run(ctx, log):
        rc, detail = first(ctx, log)
        return (rc, detail) if rc else second(ctx, log)
    return run


def verify_splits(ctx, log):
    """The reproducibility claim: same input, same seed, same splits, byte for byte."""
    fresh = json.loads((Path(ctx["run"]) / "manifests" / "hinge_split_manifest.json").read_text())
    committed = json.loads(COMMITTED_MANIFEST.read_text())
    ok = fresh["input_sha256"] == committed["input_sha256"]
    log.write("input sha256  {}  {}\n".format(fresh["input_sha256"][:16],
                                               "match" if ok else "DIFFERS"))
    for split in ("train", "dev", "test"):
        f, c = fresh["splits"][split], committed["splits"][split]
        same = f["sha256"] == c["sha256"] and f["records"] == c["records"]
        ok &= same
        log.write("{:<6} {:>5} records  {}  {}\n".format(
            split, f["records"], f["sha256"][:16], "match" if same else "DIFFERS"))
    return (0, "") if ok else (4, "splits differ from the committed manifest")


STAGES = [
    Stage("extract", "Fetch HinGE at its pinned revision and verify its SHA-256",
          lambda ctx, log: _then(keep_raw_manifest(command(
              [PY, "scripts/fetch_data.py", "--only", "hinge"],
              [PY, "scripts/fetch_data.py", "--verify", "--only", "hinge"])), place_csv)(ctx, log),
          outputs=("data/raw/hinge/HinGE.csv", "data/raw/hinge.csv"), modes=("hf",)),
    Stage("extract", "Use the local corpus file and check it against the pinned HinGE hash",
          place_csv, outputs=("data/raw/hinge.csv",), modes=("csv",)),
    Stage("validate", "Check the raw corpus for misaligned rows before building on it",
          only_pinned(command([PY, "scripts/validate_raw.py", "--only", "hinge",
                               "--fail-on-misalignment", MISALIGNMENT_GATE,
                               "--out", "{run}/reports/raw_validation.json"])),
          outputs=("{run}/reports/raw_validation.json",), modes=("hf", "csv")),
    Stage("transform", "Ingest, clean with six filters, split under the leakage gate, statistics",
          command([PY, "scripts/run_pipeline.py", "{source_args}", "--seed", "{seed}",
                   "--processed-dir", "{processed}", "--manifest-dir", "{run}/manifests",
                   "--reports-dir", "{run}/reports", "--raw-dir", "{run}/raw", "--no-run-log",
                   "{figures_flag}", "{leak_flag}"]),
          outputs=("{run}/reports/data_statistics.json", "{run}/manifests/{source}_split_manifest.json",
                   "{processed}/{source}/train.tsv", "{processed}/{source}/dev.tsv",
                   "{processed}/{source}/test.tsv")),
    Stage("verify", "Prove the splits are byte-identical to the committed manifest",
          verify_splits, modes=("hf", "csv")),
    Stage("prepare", "Build supervision and multi-reference evaluation files",
          command([PY, "scripts/build_sft_data.py", "--out-dir", "{run}/sft"]),
          outputs=("{run}/sft/test_references.jsonl", "{run}/sft/manifest.json"), modes=("hf", "csv")),
    Stage("load", "Load every stage into the SQLite warehouse",
          command([PY, "scripts/load_warehouse.py", "--stats", "{run}/reports/data_statistics.json",
                   "--processed-dir", "{processed}", "--db", "{run}/warehouse.sqlite"]),
          outputs=("{run}/warehouse.sqlite",)),
    Stage("query", "Run the warehouse demonstration queries",
          command([PY, "scripts/warehouse_demo.py", "--db", "{run}/warehouse.sqlite"])),
    Stage("monitor", "Compare with the last committed run and flag drift",
          command([PY, "scripts/monitor_pipeline.py", "--stats", "{run}/reports/data_statistics.json",
                   "--out", "{run}/pipeline_monitor.json", "--previous", str(COMMITTED_MONITOR),
                   "{drift_flag}"]),
          outputs=("{run}/pipeline_monitor.json",)),
]


def stages_for(mode):
    return [s for s in STAGES if mode in s.modes]


def run_pipeline(mode, input_path=None, seed=42, run_dir=None, synthetic_n=1200, inject_leak=0):
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    label = mode + ("_leakdemo" if inject_leak else "")
    run = Path(run_dir) if run_dir else REPO_ROOT / "out" / "pipeline" / "{}_{}".format(stamp, label)
    (run / "logs").mkdir(parents=True, exist_ok=True)
    source = "synthetic" if mode == "synthetic" else "hinge"
    processed = run / "processed" if mode == "synthetic" else REPO_ROOT / "data" / "processed"
    ctx = {"run": str(run), "seed": str(seed), "processed": str(processed), "source": source,
           "input": str(input_path) if input_path else "",
           "source_args": (["--synthetic", "--n-synthetic", str(synthetic_n)] if mode == "synthetic"
                           else ["--input", str(PIPELINE_CSV)]),
           # The committed monitor describes the real corpus, so a synthetic run is
           # compared with it for show but cannot fail on drift that is expected.
           "drift_flag": [] if mode == "synthetic" else ["--fail-on-drift"],
           # Figures need matplotlib; the rest of the chain is standard library only and
           # runs on a bare Python, as the nightly workflow does. Without it, skip only
           # the figures, and say so, rather than fail a stage over a plotting library.
           "figures_flag": [] if _has("matplotlib") else ["--no-figures"],
           "leak_flag": ["--inject-leak", str(inject_leak)] if inject_leak else []}
    if ctx["figures_flag"]:
        print("matplotlib is not installed: figures are skipped, everything else runs")

    results, failed = [], None
    for n, stage in enumerate(stages_for(mode), 1):
        rec = {"stage": stage.name, "purpose": stage.purpose, "status": "skipped",
               "seconds": None, "detail": "", "outputs": [], "log": None}
        if failed is None:
            print("[{}/{}] {:<10} {}".format(n, len(stages_for(mode)), stage.name, stage.purpose),
                  flush=True)
            log_path = run / "logs" / "{:02d}_{}.log".format(n, stage.name)
            rec["log"] = rel(log_path)
            t0 = time.time()
            with open(log_path, "w", encoding="utf-8") as log:
                try:
                    rc, detail = stage.run(ctx, log)
                except Exception as exc:              # a stage bug is a failed stage, recorded
                    log.write("\n{!r}\n".format(exc))
                    rc, detail = 1, repr(exc)
            rec["seconds"] = round(time.time() - t0, 2)
            rec["status"] = "passed" if rc == 0 else "FAILED"
            rec["detail"] = detail
            for pattern in stage.outputs:
                path = Path(pattern.format(**ctx))
                path = path if path.is_absolute() else REPO_ROOT / path
                if path.exists():
                    rec["outputs"].append({"path": rel(path), "bytes": path.stat().st_size,
                                           "sha256": sha256(path)})
            print("         {} in {:.2f}s{}".format(
                rec["status"], rec["seconds"], "  -- " + detail if detail else ""), flush=True)
            if rc:
                failed = (stage.name, rc)
        results.append(rec)

    summary = summarise(run, mode)
    report = {"run_id": run.name, "mode": mode, "seed": seed, "started": stamp,
              "demo_leak_injected": inject_leak,
              "git_commit": _git_commit(), "passed": failed is None,
              "failed_stage": failed[0] if failed else None,
              "total_seconds": round(sum(r["seconds"] or 0 for r in results), 2),
              "stages": results, "summary": summary}
    (run / "report.json").write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n",
                                     encoding="utf-8")
    (run / "report.md").write_text(to_markdown(report), encoding="utf-8")
    return report, run, (failed[1] if failed else 0)


def _has(module):
    import importlib.util
    return importlib.util.find_spec(module) is not None


def _git_commit():
    # A deployed container has no .git and often no git: the deploy sets GIT_COMMIT.
    if os.environ.get("GIT_COMMIT"):
        return os.environ["GIT_COMMIT"]
    try:
        r = subprocess.run(["git", "rev-parse", "--short", "HEAD"], cwd=REPO_ROOT,
                           capture_output=True, text=True)
    except OSError:
        return None
    return r.stdout.strip() or None


def summarise(run, mode):
    """The numbers worth showing, read from what the stages wrote."""
    out = {}
    stats_path = run / "reports" / "data_statistics.json"
    if stats_path.exists():
        s = json.loads(stats_path.read_text())
        att = s.get("attrition", {})
        out["records_ingested"] = att.get("ingested")
        out["records_removed"] = att.get("removed_total")
        out["records_kept"] = att.get("kept")
        out["filters"] = [(r["filter"], r["removed"]) for r in att.get("table", [])]
        out["splits"] = {k: v.get("records") for k, v in (s.get("splits") or {}).items()
                         if isinstance(v, dict)}
        gate = s.get("leakage_gate") or {}
        out["leakage_gate_passed"] = gate.get("passed")
        cm = s.get("code_mixing") or {}
        out["cmi_mean"] = cm.get("cmi_mean_all") or cm.get("cmi_mean")
        out["tagger_coverage"] = cm.get("tagger_coverage")
    db = run / "warehouse.sqlite"
    if db.exists():
        con = sqlite3.connect(str(db))
        names = [r[0] for r in con.execute(
            "SELECT name FROM sqlite_master WHERE type='table' ORDER BY name")]
        out["warehouse_tables"] = {n: con.execute('SELECT COUNT(*) FROM "{}"'.format(n)).fetchone()[0]
                                   for n in names}
        con.close()
    mon = run / "pipeline_monitor.json"
    if mon.exists():
        m = json.loads(mon.read_text())
        drift = m.get("drift") or {}
        out["monitor_alerts"] = drift.get("alerts") or m.get("alerts") or []
    return out


MERMAID = """```mermaid
flowchart LR
  A[extract<br/>HinGE, pinned + hashed] --> B[validate<br/>misalignment gate]
  B --> C[transform<br/>ingest · clean · split · stats]
  C --> D{{leakage gate}}
  D --> E[verify<br/>splits = committed manifest]
  E --> F[prepare<br/>SFT + multi-ref eval files]
  F --> G[(load<br/>SQLite warehouse)]
  G --> H[query]
  G --> I[monitor<br/>drift vs last run]
```"""


def to_markdown(r):
    s = r["summary"]
    lines = [
        "# Data pipeline run `{}`".format(r["run_id"]), "",
        "Generated by `scripts/pipeline.py`. Mode **{}**, seed {}, commit `{}`, {} stages in {:.1f} s.".format(
            r["mode"], r["seed"], r["git_commit"], len(r["stages"]), r["total_seconds"]), "",
        "**Result: {}**".format("every stage passed" if r["passed"]
                                else "stopped at `{}`".format(r["failed_stage"])), "",
    ] + (["> **Demonstration run:** {} test source(s) were deliberately copied into train "
          "to show the leakage gate stopping the pipeline. Nothing from this run is usable."
          .format(r["demo_leak_injected"]), ""] if r.get("demo_leak_injected") else []) + [
        MERMAID, "",
        "## Stages", "",
        "| # | Stage | What it does | Status | Time | Log |",
        "|---|---|---|---|---|---|",
    ]
    for i, st in enumerate(r["stages"], 1):
        lines.append("| {} | `{}` | {} | {} | {} | {} |".format(
            i, st["stage"], st["purpose"], st["status"] + (" — " + st["detail"] if st["detail"] else ""),
            "{:.2f} s".format(st["seconds"]) if st["seconds"] is not None else "—",
            "`{}`".format(st["log"]) if st["log"] else "—"))
    if s.get("records_ingested") is not None:
        lines += ["", "## What the data went through", "",
                  "| | Records |", "|---|---|",
                  "| Ingested (one per human reference) | {:,} |".format(s["records_ingested"]),
                  "| Removed by the six filters | {:,} |".format(s["records_removed"]),
                  "| Kept | {:,} |".format(s["records_kept"])]
        lines += ["| ↳ `{}` | {:,} |".format(f, n) for f, n in s.get("filters", [])]
        if s.get("splits"):
            lines += ["| Train / dev / test | {} |".format(
                " / ".join("{:,}".format(s["splits"][k]) for k in ("train", "dev", "test")
                           if k in s["splits"]))]
        lines.append("| Leakage gate | {} |".format(
            "passed: no source in more than one split" if s.get("leakage_gate_passed")
            else "see the transform log"))
    if s.get("warehouse_tables"):
        lines += ["", "## Warehouse", "", "| Table | Rows |", "|---|---|"]
        lines += ["| `{}` | {:,} |".format(t, n) for t, n in s["warehouse_tables"].items()]
    if "monitor_alerts" in s:
        lines += ["", "## Monitor", ""]
        lines += ["- {}".format(a) for a in s["monitor_alerts"]] or ["- no drift against the last committed run"]
    lines += ["", "## Outputs", "", "| File | Bytes | SHA-256 |", "|---|---|---|"]
    for st in r["stages"]:
        lines += ["| `{}` | {:,} | `{}` |".format(o["path"], o["bytes"], o["sha256"][:16])
                  for o in st["outputs"]]
    return "\n".join(lines) + "\n"


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0],
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    src = ap.add_mutually_exclusive_group()
    src.add_argument("--input", help="a local corpus CSV instead of fetching from Hugging Face")
    src.add_argument("--synthetic", action="store_true", help="offline: a generated corpus")
    ap.add_argument("--seed", type=int, default=42)
    ap.add_argument("--n-synthetic", type=int, default=1200)
    ap.add_argument("--run-dir", help="where this run's outputs go (default out/pipeline/<run id>)")
    ap.add_argument("--inject-leak", type=int, default=0, metavar="K",
                    help="DEMO ONLY: copy K test sources into train, to show the leakage gate "
                         "stopping the pipeline; nothing after transform runs")
    ap.add_argument("--publish", action="store_true",
                    help="also copy a passing real-corpus run's report to reports/pipeline_run.md "
                         "and .json, the copy that is committed")
    ap.add_argument("--list", action="store_true", help="print the stages and exit")
    args = ap.parse_args(argv)
    mode = "synthetic" if args.synthetic else ("csv" if args.input else "hf")

    if args.list:
        for i, s in enumerate(stages_for(mode), 1):
            print("{}. {:<10} {}".format(i, s.name, s.purpose))
        return 0
    if args.input and not Path(args.input).exists():
        ap.error("no such file: {}".format(args.input))

    report, run, rc = run_pipeline(mode, args.input, args.seed, args.run_dir, args.n_synthetic,
                                   args.inject_leak)
    print("\n{}  ({:.1f} s)".format("PIPELINE PASSED" if report["passed"]
                                    else "PIPELINE STOPPED at " + report["failed_stage"],
                                    report["total_seconds"]))
    print("report: {}".format(rel(run / "report.md")))
    if args.publish:
        if report["passed"] and mode != "synthetic" and not args.inject_leak:
            for ext in ("md", "json"):
                shutil.copyfile(run / "report.{}".format(ext),
                                REPO_ROOT / "reports" / "pipeline_run.{}".format(ext))
            print("published: reports/pipeline_run.md")
        else:
            print("not published: only a passing run on the real corpus is", file=sys.stderr)
    return rc


if __name__ == "__main__":
    sys.exit(main())
