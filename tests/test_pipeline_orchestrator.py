"""Tests for scripts/pipeline.py, the one-command data pipeline.

Run offline on the synthetic corpus, so they need no network and no HinGE file.
They check the behaviour the orchestrator exists for: every stage runs in order
and is recorded, a failing stage stops everything after it, and a run writes
nothing outside its own folder.
"""

import importlib.util
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def _load():
    spec = importlib.util.spec_from_file_location("pipeline_orchestrator", ROOT / "scripts" / "pipeline.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


pl = _load()


def _tracked_changes():
    out = subprocess.run(["git", "status", "--porcelain", "--untracked-files=no"], cwd=ROOT,
                         capture_output=True, text=True).stdout
    return sorted(out.splitlines())


def test_stage_lists_per_mode():
    names = lambda mode: [s.name for s in pl.stages_for(mode)]
    assert names("hf") == ["extract", "validate", "transform", "verify", "prepare", "load",
                           "query", "monitor"]
    assert names("csv") == ["extract", "validate", "transform", "verify", "prepare", "load",
                            "query", "monitor"]
    assert names("synthetic") == ["transform", "load", "query", "monitor"]


def test_synthetic_run_passes_end_to_end_and_writes_only_its_own_folder(tmp_path):
    before = _tracked_changes()
    report, run, rc = pl.run_pipeline("synthetic", run_dir=tmp_path / "run", synthetic_n=300)
    assert rc == 0 and report["passed"]
    assert [s["status"] for s in report["stages"]] == ["passed"] * 4
    assert (run / "report.md").exists() and (run / "report.json").exists()
    assert (run / "warehouse.sqlite").exists()
    s = report["summary"]
    assert s["records_ingested"] - s["records_removed"] == s["records_kept"]
    assert s["warehouse_tables"]["raw_records"] == s["records_ingested"]
    assert s["leakage_gate_passed"] is True
    assert _tracked_changes() == before        # nothing committed was touched


def test_a_failing_stage_stops_everything_after_it(tmp_path):
    report, run, rc = pl.run_pipeline("synthetic", run_dir=tmp_path / "run", synthetic_n=300,
                                      inject_leak=2)
    assert rc == 3 and not report["passed"] and report["failed_stage"] == "transform"
    assert [s["status"] for s in report["stages"]] == ["FAILED", "skipped", "skipped", "skipped"]
    assert not (run / "warehouse.sqlite").exists()
    assert "Demonstration run" in (run / "report.md").read_text(encoding="utf-8")


def test_cli_list_and_exit_status(tmp_path):
    out = subprocess.run([sys.executable, str(ROOT / "scripts" / "pipeline.py"), "--list"],
                         capture_output=True, text=True, check=True).stdout
    assert "1. extract" in out and "8. monitor" in out
    r = subprocess.run([sys.executable, str(ROOT / "scripts" / "pipeline.py"), "--synthetic",
                        "--n-synthetic", "300", "--inject-leak", "1", "--run-dir", str(tmp_path / "r")],
                       capture_output=True, text=True)
    assert r.returncode == 3 and "PIPELINE STOPPED at transform" in r.stdout


def test_command_expands_list_arguments_in_place(tmp_path):
    log = (tmp_path / "log.txt").open("w")
    rc, _ = pl.command([sys.executable, "-c", "import sys; print(sys.argv[1:])", "{flags}", "{x}"])(
        {"flags": ["--a", "--b"], "x": "1"}, log)
    log.close()
    assert rc == 0
    assert "['--a', '--b', '1']" in (tmp_path / "log.txt").read_text()


def test_only_timestamp_changes_in_the_raw_manifest_are_ignored():
    a = {"generated": "t1", "datasets": {"hinge": {"sha256": "x", "retrieved": "t1"}}}
    b = {"generated": "t2", "datasets": {"hinge": {"sha256": "x", "retrieved": "t2"}}}
    c = {"generated": "t2", "datasets": {"hinge": {"sha256": "y", "retrieved": "t2"}}}
    assert pl._without_timestamps(a) == pl._without_timestamps(b)
    assert pl._without_timestamps(a) != pl._without_timestamps(c)


def test_a_local_file_that_is_not_pinned_hinge_skips_validate(tmp_path, monkeypatch):
    other = tmp_path / "other.csv"
    other.write_text("english,hinglish\nhello there,hello wahan\n", encoding="utf-8")
    monkeypatch.setattr(pl, "PIPELINE_CSV", tmp_path / "placed.csv")
    monkeypatch.setattr(pl, "HF_CSV", tmp_path / "hf.csv")
    ctx = {"input": str(other)}
    log = (tmp_path / "log.txt").open("w")
    assert pl.place_csv(ctx, log) == (0, "")
    rc, detail = pl.only_pinned(lambda c, l: (9, "should not run"))(ctx, log)
    log.close()
    assert ctx["is_pinned_hinge"] is False and rc == 0 and detail.startswith("skipped")
    assert not (tmp_path / "hf.csv").exists()      # never placed where validate reads
