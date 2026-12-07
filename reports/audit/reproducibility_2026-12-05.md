# Reproducibility audit, 5 December 2026

Linear **298-99** (re-run of the first half of **298-86**). Performed by Shevkar, Yash,
against `main` at `fa68295`. This is the second pass requested by
`reports/audit/reproducibility_2026-11-09.md`. Compare exits and timings against
`commands_2026-11-09.tsv`; this pass's log is `commands_2026-12-05.tsv`.

> **Amendment, 6 December 2026 (Waghmare, 298-88).** One finding row was corrected: the
> `results/results.jsonl` row read "remains a synthetic smoke table… Do not cite
> `results.jsonl` as M1/M2". That is too broad — the file's smoke rows are individually
> labelled and rows 9–11 are the real three-seed A100 runs that report §4.5 cites. The row now
> says which rows are which, and keeps the part of the finding that does hold (those rows carry
> no `chrf++_hi`, because they were scored without `--ref-jsonl`). The correction is marked in
> the row's "vs 9 Nov" column. Nothing else in this audit was changed; the method, the step
> log and every other finding stand as Shevkar committed them.

## Method

Same method as 9 November:

- Fresh `git clone` of the GitHub repository into an empty directory.
- New virtual environment on stock Python. This machine is macOS 26 (Darwin 25.5.0) on
  Apple Silicon; the interpreter this time is **Python 3.12.15** (November used 3.9.6 from
  the Command Line Tools). Both are within the README's "demo laptop" claim.
- Commands from `README.md`, `Makefile`, and the November TSV, timed with exit codes.
- `git status` after each group that can rewrite committed files.
- **Limit.** The person running it already had `HinGE.pkl`. Its absence was re-checked
  (step 08) and fails as intended before the file is restored.

No external team ran this clone. That absence is recorded in §7 rather than papered over.

## Result in one table

35 steps: 27 succeeded, 8 failed (one of them, step 08, failed as intended).
346 tests passed, 10 skipped (~14 s). The Friday brief's "370" count was against an earlier
tip of `main` with a fuller dependency set; the demo stack on a clean clone yields 346/10.

| Severity | Finding | vs 9 Nov | Step |
|---|---|---|---|
| **None (outranks everything)** | **Frozen split manifest still regenerates byte-identically.** Real pipeline → 3,738 / 468 / 468; `git diff` on `hinge_split_manifest.json` empty. Leakage gate passed. Nightly CI (`.github/workflows/pipeline.yml`) now re-checks the same hashes. | still holds | 13, 35 |
| **Fixed** | Section 3.6 fertility/coverage mismatches. On committed artifacts, `scripts/audit_section_3_6.py` reports **50 of 50** claims trace. After a fresh real-pipeline run, only the four wall-clock timing strings drift (machine-dependent); measured counts match. | was High | 33 |
| **Fixed** | `make demo-298-70` no longer overwrites `reports/`. It writes under `out/demo/` (298-85). `git status` on `reports/` stays clean after the Makefile demo alone. | was High | 11 |
| **High (still)** | **README quickstart still overwrites committed real-data results.** The bare command `python scripts/run_pipeline.py --synthetic --n-synthetic 1200 --seed 42` (still in README) rewrites `reports/data_statistics.json` and `fig1–4` with synthetic values. The Makefile path is safe; the documented one-liner is not. Owner: Shevkar (README → `out/demo` or point at `make demo-298-70`). | still open | 07 |
| **Fixed** | Committed `reports/data_statistics.json` now includes the `stages` block and `"synthetic": false`. | was Medium | 13 |
| Medium | Full training stack still cannot install on the team's Macs (`bitsandbytes` Linux/Windows wheels only). Full stack is Linux + CUDA; demo stack is what a Mac clone gets. Owner: Singh. | still open | dry-run |
| Medium | `results/results.jsonl` **mixes smoke rows with reportable ones, and the smoke rows are labelled.** Rows 1–3 and 6–8 carry `[SMOKE, NOT REPORTABLE]` / `SMOKE, NOT REPORTABLE` in the `system` field — 48 synthetic lines on a 0.5B stand-in. Rows 9–11 are the **real 11 November A100 runs** on 197 HinGE sources at 3 seeds (M1 0-shot 40.666, M1 5-shot 38.474, M2 QLoRA 51.683), and rows 12–17 are the 1 December chrF++_hi re-scores with anchors and validity verdict. So cite rows 9–11 for M1/M2, as §4.5 does; do not cite the labelled smoke rows. **Read the `system` field before quoting any row.** Caveat that does apply: rows 9–11 have `ref_file: null` — they were scored with `--ref`, not `--ref-jsonl`, which is why they carry no `chrf++_hi`. | corrected 6 Dec (Waghmare); was "remains a synthetic smoke table" | 18 |
| Medium | Figures still differ pixel-wise across machines (font fallback). Data identical. | still open | 13, 22–24 |
| Low | `tokenizer_fertility.py --tokenizer Qwen/…` still needs the full stack under `requirements-demo.txt`. | still open | 10 |
| Low | `build_workbook2.py` / `build_report.py` still need `requirements-report.txt`, which the README install block still omits. | still open | 26, 30–32 |
| Low | `analysis/README.md` still documents `--cmi-only --conll data/hinge_tagged.conll`; the file still does not exist. | still open | 19 |
| Low | Pilot agreement CSVs still unrated → exit 1. Gold set still 0 items (`--allow-empty` passes). | still open | 15–17 |
| Low | `make presubmit` still does not exist. | still open | 28 |
| Info | Primary metric changed 1 December to **chrF++_hi** (`reports/metric_registration_2026-12-01.md`). Seeded runs still carry seed/commit/GPU-hours via `runs/*.json` and `common/run_contract.py`. | new | — |
| Info | `make demo` (live prototype) is present and dry-runs clean after the 298-85 interpreter fix. | new | 34 |

## What reproduced exactly

- `data/processed/manifests/hinge_split_manifest.json`
- Measured values in `reports/data_statistics.json` (timestamps and stage timings vary)
- `reports/variant_cost_hinge.json` burden figures
- Real HinGE fertility in `reports/fertility.csv` (English 1.247 / Hinglish 1.636 — no longer the synthetic-slice numbers the November audit warned about)
- 346 passed / 10 skipped under `requirements-demo.txt`

End to end, clone → demo install → real-corpus manifest: under a minute of commands plus pip, given `HinGE.pkl` (or `scripts/fetch_data.py --only hinge`).

## Not covered

- GPU arms beyond what is already banked (M3, Control A/B, M4, mBART baseline).
- Byte-identical figures across OS/fonts.
- An outside team's independent clone report — **does not exist**; this audit is the team's own.

## Suggested fixes, smallest first

1. Change the README synthetic one-liner to `make demo-298-70` (or pass `--reports-dir out/demo/reports` and friends). Owner: Shevkar.
2. Mention `requirements-report.txt` and "full stack = Linux + CUDA" in the README install block. Owner: Singh.
3. Pin DejaVu Sans in figure scripts. Owner: whoever next touches figures.
4. Replace `make presubmit` references or add the target. Owner: Singh.
