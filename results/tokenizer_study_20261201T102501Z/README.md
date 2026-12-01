# Tokenizer root-cause study — run of 2026-12-01

`notebooks/tokenizer_root_cause_study.ipynb` executed headlessly by nbconvert on a
Colab T4 (fp16 + nf4-double, batch 4), commit `dea541c`, 09:46–10:24 UTC,
0.576 GPU-hours. Drive copy: `lrcs-results/tokenizer_study_20261201T102501Z/`.
Every file under `out/` is the notebook's own output, unedited.

| file | what |
|---|---|
| `out/run_manifest.json` | provenance: GPU, dtype, commit, panel, GPU-hours |
| `out/decision_rules.json` | H1/H2 rules, written before any result (09:47:36) |
| `out/fertility_panel.csv` | Part A: fertility and spelling-variant burden, 7 tokenizers |
| `out/h1_decomposition.json` | H1: **inconclusive** (fertility ratio 3.41, burden ratio 1.56) |
| `out/model_panel.json`, `out/model.*.json` | Part B: per-byte NLL and timing per backbone |
| `out/zeroshot.*.txt` | the 197 zero-shot hypotheses per backbone |
| `out/scores.json` | Part C: every metric per backbone, with FLOOR and CEILING anchors |
| `out/h2_correlation.json` | H2: supports by the rule (rho −0.8, n 4, CI [−0.8, −0.2]) |

The result that mattered most was not H1 or H2. The English source submitted
unchanged scores **62.15 chrF++**; the best backbone 53.87; the committed M2 run
51.68 on the same 197 sources; a human translator 33.90. chrF++ on this corpus
ranked English retention. That is why the primary metric was re-registered on
2026-12-01 — see `reports/metric_registration_2026-12-01.md`.
