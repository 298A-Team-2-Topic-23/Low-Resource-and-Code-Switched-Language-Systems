# 6.1 Evaluation Harness

Linear **298-92** (parent **298-14**, **298-59**, **298-79**). **Author:** Waghmare, Sarvesh —
drafted 6 December from committed artifacts. **Owner:** Thomas Lnu, Shibin Biji, who built the
harness, the bootstrap and the pre-registered decision rule. **Needs his review before
submission.**

One command produces a scored run on the frozen splits:

```bash
python evaluation/run_eval.py \
    --hyp out/m2.s13.txt out/m2.s42.txt out/m2.s1337.txt \
    --ref-jsonl data/sft/hinge/test_references.jsonl \
    --system "Model 2 QLoRA" --out results/results.jsonl
```

`--ref-jsonl` carries the English sources, which the primary metric needs. One hypothesis file
per seed gives mean ± std over seeds; `--report results/results.jsonl` prints the whole table
back with its anchors and validity verdict.

## 6.1.1 What it computes, and why each metric is there

| Metric | Role |
|---|---|
| **chrF++_hi** | **PRIMARY**, registered 2026-12-01. chrF++ over what the system had to *produce*: every token the tagger marks as retained from the English source, or as punctuation, is removed from hypothesis and references alike before scoring. Untouched English scores **0 by construction** |
| chrF++_hi (normalised) | the same tokens after spelling normalisation; the gap to the raw variant is the **spelling gap** on produced material only |
| chrF++ | the 2026-11-11 primary, kept for continuity with Workbook 2. On HinGE it ranks English retention — untouched English 62.15, a human translator 33.90 — so it is reported, never ranked on (§6.5.1) |
| chrF++ (normalised) | spelling variants mapped to group labels via `analysis/spelling_variants.tsv` |
| BLEU | reported for comparability, and unreliable here **by design** — §6.5.2 shows it preferring an undertrained model by 17 points |
| ROUGE-L, WER | computed on case- and punctuation-folded tokens, spelling left alone, so they see the same words Gahoi et al. (2022) Table 2 was scored on (§4.6) |
| TER | edit distance *with shifts*, so a reordered constituent is charged once rather than as a run of substitutions. Hinglish reorders freely, which is exactly what WER cannot distinguish from being wrong |
| CMI, SPF, M-index, % mixed, tagger coverage | the code-mixing family, committed in §4.4 as a second metric family **before any result existed** |

Every metric is reported as mean ± std over seeds, plus a 95% confidence interval from a
**1,000-sample bootstrap over test items** (`--bootstrap N`, 0 disables).

## 6.1.2 The decision rule is a constant in the code, not a sentence in a report

`DECISION_RULE` in `evaluation/run_eval.py`, registered **2026-11-11** and unchanged by the
1 December metric replacement:

```python
DECISION_RULE = {"registered": "2026-11-11", "metric": PRIMARY_METRIC["metric"],
                 "null_floor": 1.0, "seed_std_multiplier": 2.0, "alpha": 0.05,
                 "success_gain": 3.0, "bootstrap_samples": 1000, "bootstrap_seed": 12345}
```

- **Threshold** = `max(1.0, 2 × the control arm's seed std)`. A difference smaller than the
  seeds' own spread is not a result.
- **`improvement`** requires all three of: difference ≥ threshold, the paired 95% CI entirely
  above zero, and *p* < 0.05. **`worse`** is the mirror. Everything else is **`null`**, and a
  null is reported as a finding, not omitted.
- **`meets_success_bar`** (AI-1) additionally requires a gain ≥ 3.0 *and* non-overlapping seed
  error bars. It returns **`None`** when either arm has one seed, because there are no error
  bars to compare — so a single-seed arm cannot be awarded a verdict by accident.

Because the rule lives beside the numbers it judges, a figure a reader sees and the rule that
produced it cannot drift apart. The same constant is what the ablation's thresholds are derived
from (§6.3).

## 6.1.3 The anchors, which are what caught the metric defect

`anchors()` runs on every `--ref-jsonl` call and prints three reference points on the same
metrics as the systems:

| Anchor | What it is |
|---|---|
| **FLOOR** | the English source submitted **unchanged**. A system below this line is beaten by doing nothing |
| **CEILING** | reference #1 scored against the *other* references for the same source — a human translator. Computed on the 194 sources that have a second reference, with the floor recomputed on that same subset so the pair is comparable |
| **SHUFFLE** | reference #1 against the held-out references of the **next** source in the subset — a human translating the *wrong* sentence. A fixed rotation, so it reproduces without a seed |

**These are a validity rule, not decoration.** The primary metric is **accepted only if CEILING >
SHUFFLE**. If a human translating the right sentence cannot beat a human translating a different
one, the metric is measuring Hindi-ness rather than content, and the harness reports **REJECTED**
in place of a ranking. On HinGE: **CEILING 24.311 vs SHUFFLE 9.416 → ACCEPTED**, coverage 197 of
197.

This machinery is why the project found its own worst defect. Scoring the floor on the *old*
primary returned **62.15** — above every system and above a human — and the harness said so in
its own output before any reader noticed (`evaluation/run_eval.py`, commit 693a9b6: *"chrF++ ranks
English retention, not translation quality"*). §6.5.1 is the consequence.

## 6.1.4 How a number traces back to its run

`results/results.jsonl` is append-only, one JSON object per scored run, each carrying:
`timestamp`, `system`, `n_seeds`, `n_lines`, every metric as mean/std/ci95, the **per-seed**
values, `normalisation_coverage`, the `bootstrap` settings (1000 samples, seed 12345), the
`anchors` block with its validity verdict, and the `hyp_files` and `ref_file` it was scored from.

Training provenance is separate and joins on the seed: `runs/<timestamp>_<name>_seed<n>.json`,
written by `common/run_contract.py` (298-73), carries the config, the git commit, the GPU model
and the GPU-hours. So a reported figure resolves to a hypothesis file, a seed, a commit and a
machine.

**One caveat the file demands and §7 flags.** `results.jsonl` mixes smoke runs with reportable
ones. The smoke rows are labelled in the `system` field — `[SMOKE, NOT REPORTABLE]`, 48 synthetic
lines on a Qwen2.5-0.5B stand-in, kept as evidence that §4.4's metrics predate any real result.
**Read the `system` field before quoting any row.** §6.2 quotes rows 9–11.

## 6.1.5 Comparisons

`--vs-hyp` runs a **paired** bootstrap against another system over the same test items;
`--compare` applies the pre-registered rule to one arm against another; `--ladder` walks a chain
of arms (M1 → M2 → Control A → M3). Since 1 December all three accept `--ref-jsonl`, which the
11 November merge note had deferred.

**What was not run.** The reported M1-to-M2 comparison has **no paired bootstrap**, because the
notebook never called `--vs-hyp` and the generations it would need were not retained (§4.5.7,
§6.5.4). The capability exists and is tested; it was not used on the run the report leads with.

---

# 6.2 Benchmark Results

Linear **298-92**. Same authorship note as §6.1.

Three seeds (13, 42, 1337), 197 HinGE test sources, 468 references, multi-reference scoring,
frozen splits (`hinge_split_manifest.json`, test SHA-256 `6ac5d302fe34dd66`).
**Hardware: NVIDIA A100-SXM4-40GB** for every row below; the ablation in §6.3 ran on an
NVIDIA L4. From `results/results.jsonl` rows 9–11.

## 6.2.1 The table

| System | chrF++_hi | raw chrF++ | BLEU | ROUGE-L | WER ↓ | seeds | hardware |
|---|---:|---:|---:|---:|---:|---:|---|
| **a human translator (CEILING)** | **24.311** | 33.90 | 14.70 | 0.289 | 0.889 | — | — |
| M1 zero-shot (0-shot) | — *(see below)* | 40.666 ± 0.000 | 23.120 ± 0.000 | 0.416 ± 0.000 | 0.750 ± 0.000 | 3 | A100 |
| M1 zero-shot (5-shot) | — | 38.474 ± 1.004 | 16.110 ± 1.829 | 0.362 ± 0.021 | 0.824 ± 0.020 | 3 | A100 |
| **M2 QLoRA NF4** | — | **51.683 ± 1.154** | 38.749 ± 1.287 | 0.506 ± 0.012 | **0.639 ± 0.023** | 3 | A100 |
| *M2, same recipe re-run on L4 (§6.3 reference arm)* | *19.832 ± 0.224* | *51.809 ± 0.627* | *40.114 ± 0.061* | *0.508 ± 0.002* | *0.627 ± 0.007* | *3* | *L4* |
| **SHUFFLE anchor** | **9.416** | 11.00 | — | — | — | — | — |
| **FLOOR — English unchanged** | **0.000** | **62.149** | 71.798 | 0.640 | 0.457 | — | — |
| mBART baseline (Gahoi et al. 2022) | **not run** | not run | not run | not run | not run | — | §4.6 |

95% CIs, raw chrF++: M1 0-shot [38.565, 42.962], M1 5-shot [36.662, 40.336],
**M2 [49.641, 53.730]**.

## 6.2.2 Reading this table honestly

**Five things a reader needs, none of which the numbers say by themselves.**

**1. The chrF++_hi column is empty for the three reported rows, and that is the single biggest
gap in this report.** The 11 November notebook's collection cell zipped run records and scores
but **not the generated outputs**, and they died with the Colab runtime. So the project's
reported model **has never been scored on the metric it is now judged by**, and cannot be. The
italic row is the nearest substitute: the same recipe, three seeds, re-run for the ablation —
but on an L4, so it is a re-run and not the reported artifact. §6.5.4 treats this as a finding.

**2. Read raw chrF++ against its floor, not as a ranking.** Untouched English scores **62.149**
on it. M2's 51.683 is **10.5 points below doing nothing**, and the +11.017 M1→M2 gain is a
retention effect as much as a quality effect. This is why the metric was replaced on 1 December
(§6.5.1), and why BLEU's 71.798 for the floor should stop anyone reading BLEU here either.

**3. M1 0-shot's ± 0.000 is not stability.** Decoding is greedy, so the seed cannot change the
output; all three seeds produced byte-identical text. Read it as *"seed is inapplicable here."*
Three seeds of M1 0-shot was structurally redundant compute. M1 5-shot does vary (± 1.004)
because its exemplars are seed-sampled, and M2 varies (± 1.154) because training does.

**4. Few-shot prompting makes M1 worse, on every metric.** 38.474 against 40.666 raw chrF++,
16.110 against 23.120 BLEU, 0.824 against 0.750 WER. Five in-context Hinglish examples do not
help this base model and measurably hurt it, which is why **0-shot is the honest M1 baseline**.
The smoke profile showed the same direction on a 0.5B stand-in.

**5. There is no reproduced baseline on this table.** The mBART row is empty and §4.6 says why.
On the project's own standard — Workbook 2 §4.4, *no model result can be interpreted until the
harness reproduces a published number* — the three reported rows are **uninterpreted measurements
rather than validated results**. The M1-to-M2 contrast is internal and still meaningful; the
comparison to the literature is absent.

## 6.2.3 The result that survives the metric change

The code-mixing family was committed in §4.4 **before any result existed**, and it is unaffected
by the chrF++ defect. From `reports/codemixing_systems.json`:

| Code-mixing metric | Human references | M1 0-shot | **M2 QLoRA (3 seeds)** | M2 − human |
|---|---:|---:|---:|---:|
| CMI | 25.860 | 22.707 | **24.782** ± 0.42 | −1.078 |
| CMI, mixed sentences only | 30.256 | 32.415 | **28.550** ± 0.48 | −1.706 |
| % of sentences mixed | 85.47 | 70.05 | **86.80** ± 0.00 | +1.33 |
| Switch-point fraction | 0.2366 | 0.3063 | **0.2446** ± 0.004 | **+0.008** |
| M-index | 0.6956 | 0.9228 | **0.6918** ± 0.024 | **−0.004** |
| Tagger coverage | 0.686 | 0.718 | 0.729 ± 0.012 | +0.043 |

**M2 lands essentially on the human target on every measure** — M-index within **0.004**,
switch-point fraction within **0.008**. That is not surface agreement with the references; it is
the code-switching behaviour the references exhibit. M1, by contrast, has an M-index of 0.9228
against the human 0.6956: it mixes far more evenly across languages than a human does, while
mixing in only 70% of sentences against the human 85%.

**Devanagari leakage is eliminated outright.** M1 produced 3 Devanagari-bearing outputs of 197;
**M2 produced 0 on all three seeds.** For a project whose target is *Romanised* Hinglish that is
a categorical fix, and it is invisible to every quality metric in §6.2.1.

**The single most defensible claim in this report** is that these two metric families were both
registered in advance, that they disagreed, and that the disagreement was traced rather than
resolved in the project's favour. Raw chrF++ alone would have licensed "M2 learned to
code-switch" at +11.017 — from a model scoring 10.5 points below doing nothing.

## 6.2.4 Compute

**15.441 GPU-hours spent of a 165-hour cap** (`python scripts/run_summary.py`). The reported
A100 session that produced every row in §6.2.1 is **1.508** of it, of which M2's three training
seeds are **1.277**. The largest single consumer is the §6.3 ablation at **11.613**, which was
not in the 298-72 plan. §6.5.5 explains why the ledger's forward projection cannot currently be
quoted: no run is booked against an arm, so M1's and M2's finished hours are counted twice.
