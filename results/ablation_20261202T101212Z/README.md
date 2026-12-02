# M2 ablation — registered run, 2026-12-02 10:12–23:14 UTC

`notebooks/m2_ablation_study.ipynb` at commit `91ddf45` (main, after PR #76), executed
headlessly by nbconvert on a Colab **NVIDIA L4** (nf4-double, bf16, batch 2 × accum 16),
11.613 GPU-hours of training plus 0.789 of generation. Drive copy of the whole runner
tree: `lrcs-results/ablation_20261202T101212Z/` (13 zip parts, mostly adapter weights,
which are not kept). A first attempt at 10:01 UTC died in the data cell on a stale
`validate_raw.py --input` flag (fixed in PR #76, `63c18a0`); nothing from it is used.

The report is `reports/ablation_m2.md` (table regenerated, see its *Corrections and
departures*) and `reports/ablation_m2.json` (as the notebook wrote it). Scores and paired
bootstraps are the 14 rows of `results/ablation.jsonl`; GPU-hours are the 31 run records
`runs/20261202T*.json`.

| file | what |
|---|---|
| `ablation_preregistration.json` | thresholds, budget, P1/P2 with refutation conditions; written before any arm trained (10:14 UTC) |
| `ablation_verdict_threshold.json` | max(1.0, 2 × reference seed std 0.224) = **1.0**, computed after stage 2 and before any verdict |
| `as_produced/ablation_m2.md` | the report exactly as the notebook wrote it, with the mislabelled delta/CI/p columns |
| `codemix/codemix_<arm>.json` | CMI, switch-point fraction, M-index per arm-seed, plus the human target and English floor |
| `curves/<arm>.s<seed>.loss_curve.json` | train and validation loss per arm-seed (15 files) |
| `hyps/abl.<arm>.s<seed>.txt` | the 197 test hypotheses per arm-seed, 15 files (12 stage-2 arm-seeds + 3 single-seed arms) — the generations the committed 2026-11-11 M2 did not keep |
| `m2_ablation_study.executed.ipynb` | every cell output, including the promotion table and the budget gate's 4.0 GPU-h estimate |

## Headline, on the registered primary chrf++_hi

Validity ACCEPTED (ceiling 24.311 vs shuffle 9.416). Reference arm, three seeds:
**19.832 ± 0.224**; raw chrF++ 51.809 ± 0.627, matching the committed 2026-11-11 M2
(51.683 ± 1.154). First measurement of the recipe on the primary.

- **P1 SUPPORTED.** Epochs 0.16 / 1.0 / 3.0: chrf++_hi 6.54 → 15.69 → 19.83, raw chrF++
  57.20 → 54.65 → 51.81, CMI 10.1 → 21.3 → 25.6 (human 25.9). Raw and primary move in
  opposite directions along one controlled axis: the retention artefact under control.
- **P2 SUPPORTED.** `attn_only` 17.158 ± 0.094, −2.674 [−3.991, −1.369] vs reference.
- `epochs_016` and `epochs_1` **worse** (−13.29, −4.14). `rank8`, `loss_full`, `load_best`
  not shown at one seed; `load_best` +0.978, 0.022 under promotion.

## Departures

Stage-2 soft budget 5.0 GPU-h estimated at 4.0 from the A100 prior, cost 5.42 on the L4;
the gate did not fire. Recorded in `reports/ablation_m2.md`; generator fixed to estimate
from measured seed-42 cost. Run records carry `git_commit … -dirty`: the notebook writes
pipeline outputs and `out/` into the clone while it runs, nothing hand-edited.
