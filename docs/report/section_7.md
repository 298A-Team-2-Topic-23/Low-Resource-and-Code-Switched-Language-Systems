# 7. Reproducibility and Limitations

**Author:** Shevkar, Yash · **Date:** 5 December 2026 · **Against `main`:** `fa68295`
**Linear:** 298-99 (re-run of 298-86 part 1)
**Audit log:** [`reports/audit/reproducibility_2026-12-05.md`](../../reports/audit/reproducibility_2026-12-05.md),
[`commands_2026-12-05.tsv`](../../reports/audit/commands_2026-12-05.tsv)

This section answers the final-report reproducibility checklist against a fresh clone of the
repository, not against a developer's working tree. The November audit
([`reproducibility_2026-11-09.md`](../../reports/audit/reproducibility_2026-11-09.md)) asked to be
re-run in the last week before 5 December; that re-run is this document's evidence.

## 7.1 Checklist

| Requirement | Status on `fa68295` | Evidence |
|---|---|---|
| Pinned environment and lockfile | **Met for the demo path.** `requirements-demo.txt` installs on macOS arm64 and Linux. The full stack (`requirements.txt`) still fails on macOS because `bitsandbytes==0.47.0` ships no arm64 wheel — documented as Linux + CUDA only. | Audit steps 03–04; November medium finding still open |
| Seeds recorded for every reported run | **Met.** Every banked run under `runs/` and the run-contract schema carries seed, commit, and GPU-hours. M1/M2 A100 seeds are 13, 42, 1337. | `runs/*.json`, `common/run_contract.py`, `reports/m1_m2_comparison.md` |
| Experiment tracking (config, metrics, artifacts) | **Met.** `common/run_contract.py` (298-73) plus the older `RunLogger`; ablation and tokenizer-study directories under `results/` keep hyps, curves, and pre-registration JSON. | `results/ablation_20261202T101212Z/`, `results/tokenizer_study_*` |
| Dataset versioning | **Met, and the critical check still holds.** Regenerating the HinGE split from `hinge.csv` with seed 42 rewrites `hinge_split_manifest.json` with a **byte-identical** file (3,738 / 468 / 468). Nightly CI re-verifies the hashes. | Audit step 13; `.github/workflows/pipeline.yml` |
| Documented hardware and approximate runtime | **Met for what has been run.** Pipeline: laptop CPU, ~5 s real / ~2 s synthetic. M1/M2: A100-SXM4-40GB, 1.508 GPU-h for three seeds. Ablation: L4. Demo path and MLX laptop deviation are recorded, not absorbed. | `docs/COMPUTE_BUDGET.md`, `reports/m1_m2_comparison.md`, demo runbook |
| README an outsider can follow | **Mostly met, with one trap.** Fresh clone + `requirements-demo.txt` + tests + `make demo-298-70` succeeds without asking anyone. The bare README synthetic one-liner still overwrites committed `reports/` artifacts — use the Makefile target instead. | Audit steps 07 vs 11 |

**External clone report.** The template asks another team to clone the repository without our help
and report what happened. **No such external report exists.** The evidence below is two clean-clone
audits by the same author (9 November on `fbd1f65`, 5 December on `fa68295`). A documented
absence is preferred to a vague claim that "anyone can run it."

## 7.2 What changed since 9 November

- **113 commits** on `main` after `fbd1f65` (brief counted 32 at `3322524`; tip is now `fa68295`).
- **Primary metric** registered 1 December as **chrF++_hi**
  ([`metric_registration_2026-12-01.md`](../../reports/metric_registration_2026-12-01.md)). Raw
  chrF++ remains in older tables with an explicit floor note (do-nothing English = 62.15 on HinGE
  test).
- **Test suite:** 346 passed, 10 skipped on the demo stack in ~14 s (brief's 370 was a fuller
  install against an earlier tip).
- **Synthetic-demo overwrite of `reports/`:** fixed for `make demo-298-70` (writes `out/demo/`);
  **not** fixed for the README one-liner. Owner: Shevkar.
- **Section 3.6 trace:** fertility/coverage mismatches closed; `audit_section_3_6.py` is 50/50 on
  committed artifacts. Owner of the fix: Waghmare.
- **`data_statistics.json` stages block:** now committed.
- **Real fertility:** `reports/fertility.csv` is measured on real HinGE (English 1.247, Hinglish
  1.636), not the synthetic slice the November audit warned about.
- **`make demo` live prototype:** interpreter mismatch fixed (298-85); dry-run clean.

## 7.3 What still fails (with owners)

| Finding | Owner / issue |
|---|---|
| README `--synthetic` one-liner overwrites `reports/` | Shevkar — fix README or default paths |
| Full `requirements.txt` on macOS arm64 | Singh — document Linux+CUDA; keep demo path |
| Figure pixel drift across fonts | Next figure change — pin DejaVu Sans |
| `make presubmit` referenced, missing | Singh |
| Pilot ratings empty; gold set 0/800 | Savalia — 298-55 (moves to 298B) |
| `data/hinge_tagged.conll` documented, absent | Waghmare |
| Report builders need `requirements-report.txt` | Singh — mention in README install |
| mBART baseline never run | Thomas Lnu — 298-52 (15 GPU-h in §8) |
| M3 / Control A / Control B / M4 never trained | 298B plan in §8 |

## 7.4 Limitations of the reported results

- **Metric inversion.** Raw chrF++ on this test set ranks English retention above translation
  quality (floor 62.15 vs human 33.90). Rankings that pre-date 1 December must be read through
  that floor, or re-scored on chrF++_hi.
- **One model in 298A.** M2 is the trained system; M3 and M4 are planned, not missing by accident.
- **No outside reproduction** of the GPU runs. Adapters and full hypothesis dumps for the
  three-epoch A100 M2 were not all retained for chrF++_hi re-score; the ablation's reference arm
  is the planned measurement.
- **Baseline non-reproduction.** MixMT Subtask-1 test was never released; Gahoi vocabulary was
  never released. §4.6 records this; it is not a silent skip.
- **Demo laptop ≠ training machine.** Anyone following only `requirements-demo.txt` can rebuild
  data artifacts and the warehouse demo, not M1–M4.

## 7.5 Bottom line

A stranger with `HinGE.pkl` (or `fetch_data.py`), Python 3.9+, and `requirements-demo.txt` can
reproduce the frozen splits, the warehouse demo, and the test suite from a clean clone in under a
minute of commands. They cannot install the training stack on a Mac, must avoid the README's bare
`--synthetic` line if they care about a clean `git status`, and will not find an external team's
clone report — only this audit and its November predecessor.
