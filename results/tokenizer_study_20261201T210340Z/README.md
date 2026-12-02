# Tokenizer root-cause study — registered run for H2′, 2026-12-01 21:03Z

`notebooks/tokenizer_root_cause_study.ipynb` at commit `e30431d` (main, after PR #71),
executed headlessly by nbconvert on a Colab T4 (fp16 + nf4-double, batch 4),
21:03–21:28 UTC, 0.361 GPU-hours. Drive copy: `lrcs-results/tokenizer_study_20261201T210340Z/`.
Every file under `out/` is the notebook's own output, unedited.

This is the first run in which **H2′** was pre-registered (`out/decision_rules.json`,
written 21:04:20, before any model loaded) and judged. The rule, its motivation and
its validity gate are in `reports/metric_registration_2026-12-01.md`.

| file | what |
|---|---|
| `out/decision_rules.json` | H1, H2 **and H2_prime**, written before any result |
| `out/h1_decomposition.json` | H1: inconclusive (fertility ratio 3.41, burden ratio 1.56) |
| `out/h2_correlation.json` | H2 on raw chrF++: supports (ρ −0.8), as first registered |
| `out/h2_prime_correlation.json` | **H2′ on chrF++_hi: SUPPORTS** — ρ(per-byte NLL) −1.0 [−1.0, −0.8], ρ(burden) +0.8 [+0.4, +1.0], n 4; validity ACCEPTED (ceiling 24.31 vs shuffle 9.42) |
| `out/scores.json` | every metric per backbone, with floor, ceiling, shuffle and the validity verdict from the harness |
| `out/zeroshot.*.txt` | the 197 zero-shot hypotheses per backbone |

## Read this before quoting H2′

The four hypothesis files are **byte-identical** to the first run's
(`results/tokenizer_study_20261201T102501Z/`): greedy decoding, the same
quantisation, the same GPU class and the same 197 sources regenerate the same
text. That is reproducibility across Colab sessions, verified. It also means
H2′ was judged on exactly the data that motivated it: the rule was written
before the numbers were recomputed, but the numbers were not new. H2′ is
supported on the pre-registered rule, on data not independent of the
observation that produced the rule. The independent test is a wider panel —
backbones not in this run — under the same rule, which `H2_prime` already
admits at any n ≥ 4.
