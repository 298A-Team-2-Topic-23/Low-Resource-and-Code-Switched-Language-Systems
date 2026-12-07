# 6.3 Ablation Study

Linear **298-83**. **Author:** Waghmare, Sarvesh — drafted 6 December from
`reports/ablation_m2.md`. **Owner:** Thomas Lnu, Shibin Biji, whose issue this is and whose
decision rule it applies. **Needs his review before submission**, in particular the verdict
column in §6.3.3.

Seven arms, each a **single change** from the committed M2 recipe, run on an **NVIDIA L4** on
2026-12-02 between 10:12 and 23:14 UTC by `notebooks/m2_ablation_study.ipynb` at commit
`91ddf45fb81a`. Full record: `reports/ablation_m2.md`; the file as the notebook wrote it is kept
at `results/ablation_20261202T101212Z/as_produced/ablation_m2.md`.

## 6.3.1 What was fixed before any arm trained

The point of pre-registration is that the thresholds cannot be chosen after seeing the numbers.
Three things were written to disk before the first arm started:

| Fixed in advance | Value | Where |
|---|---|---|
| Primary metric | **chrf++_hi** | registered 2026-12-01, `reports/metric_registration_2026-12-01.md` |
| **Promotion threshold** | **1.0** — the decision rule's own floor | `out/ablation_preregistration.json` |
| **Verdict threshold** | **1.0** = `max(1.0, 2 × the reference arm's seed std)`, computed before any verdict | `out/ablation_verdict_threshold.json` |
| Predictions P1, P2 | below | the notebook's §4 |
| Stage-2 soft compute budget | 5.0 GPU-hours | `out/ablation_preregistration.json` |

**Metric validity, checked on this corpus before the arms are read:** CEILING **24.311** vs
SHUFFLE **9.416** → **ACCEPTED** (§6.1.3). A human translating the right sentence beats a human
translating the wrong one by 14.9 points, so the metric separates content from Hindi-ness. Had it
failed, the harness would report REJECTED in place of a ranking.

## 6.3.2 The pre-registered predictions

| | Claim | Outcome |
|---|---|---|
| **P1** | CMI rises with training length and chrf++_hi does not fall, one recipe held fixed | **SUPPORTED** |
| **P2** | attention-only scores below all seven linear projections on chrf++_hi | **SUPPORTED** |

Both were written down before the arms ran, and both held. P1 is the more interesting one,
because it is the controlled version of a contrast the November comparison could only observe —
runs A and B there differed in quantisation, framework and precision as well as in training
length, so that comparison was *consistent with* the mechanism rather than a demonstration of it.
This ablation changes training length and nothing else:

| epochs | chrf++_hi | raw chrF++ | CMI (human 25.86) |
|---:|---:|---:|---:|
| 0.16 | 6.538 | 57.199 | 10.06 |
| 1.0 | 15.691 | 54.648 | 21.29 |
| **3.0** | **19.832** | 51.809 | **25.55** |

Code-mixing climbs monotonically toward the human target while the *old* primary metric falls
monotonically away from it. That single column pair is the project's central evaluation finding
and §6.5.2 develops it.

## 6.3.3 Results

Reference arm = the committed M2 recipe at three seeds: **chrf++_hi 19.832 ± 0.224**.
`delta chrf++_hi` is a **paired bootstrap against the reference over the same test items**,
1,000 samples, seed 12345.

| Arm | What it changes | seeds | chrf++_hi | Δ vs reference | 95% CI | *p* | **Verdict** |
|---|---|---:|---:|---:|---|---:|---|
| `reference` | — | 3 | **19.832 ± 0.224** | — | — | — | *control* |
| `epochs_016` | 3 epochs → 0.16 | 3 | 6.538 ± 0.473 | **−13.293** | [−14.938, −11.619] | 1.0000 | **worse** |
| `epochs_1` | 3 epochs → 1 | 3 | 15.691 ± 0.718 | **−4.141** | [−5.499, −2.755] | 1.0000 | **worse** |
| `attn_only` | seven projections → attention only | 3 | 17.158 ± 0.094 | **−2.674** | [−3.991, −1.369] | 1.0000 | **worse** |
| `rank8` | LoRA rank 32 → 8 | **1** | 18.682 | −0.938 | [−2.382, +0.484] | 0.9110 | *no verdict at 1 seed* |
| `loss_full` | completion-only loss → full | **1** | 18.847 | −0.772 | [−2.289, +0.728] | 0.8290 | *no verdict at 1 seed* |
| `load_best` | final checkpoint → best by validation loss | **1** | 20.597 | **+0.978** | [−0.624, +2.580] | 0.1390 | *no verdict at 1 seed* |

Raw chrF++, BLEU, TER, WER, ROUGE-L, the spelling gap and the three code-mixing measures for
every arm are in `reports/ablation_m2.md`. Raw chrF++ is reported there for continuity with
Workbook 2 only — untouched English scores 62.15 on it, so it is not a ranking (§6.5.1).

## 6.3.4 What the recipe's choices are worth

**Training length does nearly all the work.** Cutting 3 epochs to 0.16 costs **13.293** chrf++_hi
— two thirds of the reference arm's entire score — and collapses CMI from 25.45 to 9.89 against a
human 25.86. Cutting to 1 epoch still costs **4.141**. Both clear the threshold with intervals
far from zero.

**The extra projections earn their place, and this was predicted.** Targeting attention only —
the common shortcut — costs **2.674**, three seeds, CI [−3.991, −1.369]. §4.5.1 asserts that all
seven linear projections matter; this is the measurement behind the assertion, and P2 called it
in advance.

## 6.3.5 The null results, which the template asks for by name

*"If removing a component changes nothing, report that; it is a finding, and often a more
interesting one than a small win."*

**Three arms did not clear the threshold**, and all three ran at **one seed**:

- **`rank8`** — dropping LoRA rank from 32 to 8 costs 0.938, *p* 0.911, CI spanning zero. Rank 8
  holds alpha/r fixed at 2, so this measures capacity at constant update scaling. On this
  evidence **rank barely matters**, which would be a real finding about where the method's value
  sits — four times fewer adapter parameters for under a point.
- **`loss_full`** — computing loss over the prompt as well as the completion costs 0.772,
  *p* 0.829. §4.5.2 defends completion-only masking by argument; this is the only measurement of
  it, and it points the right way without reaching significance.
- **`load_best`** — selecting the best checkpoint by validation loss instead of the final one
  gains **+0.978**, *p* 0.139 — **0.022 under the promotion threshold of 1.0.**

**The honest reading is that these are not null results; they are unmeasured ones.** The
pre-registered rule declines to issue a verdict at one seed, by design, because `meets_success_bar`
returns `None` without error bars to compare (§6.1.2). "Measured once" is not the same claim as
"no effect", and this section does not report it as one. The project could not buy the seeds: the
ablation had already spent 11.613 GPU-hours (§6.3.7).

**`load_best` is the one that should bother us.** Missing promotion by 0.022 is not a result, and
it cannot be claimed. But the arm was there to probe a specific worry, and it found what the
worry predicted: **every full arm's validation loss bottomed at step 225 of 351**. The reported
M2 adapters are the step-351 checkpoints. So the project is reporting a checkpoint it has
evidence against, and a better one it is not entitled to claim. §4.5.7 and §6.5.5 carry this.

## 6.3.6 What this does not establish

- **Main effects only.** Every arm is a single change from the reference, so no interaction
  between two choices is measured.
- **One corpus, one base model, 197 test sources.**
- **Three arms at one seed**, as above.
- The reference arm here re-runs the §4.5 recipe **on an L4, not the A100** the reported M1/M2
  numbers came from, so it is the recipe's first chrF++_hi measurement but not the reported
  artifact's (§6.2.2).

## 6.3.7 Cost, and a soft budget that did not hold

**11.613 GPU-hours of training**, plus **0.789** generating the test hypotheses — 31 run records
under `runs/20261202T*.json`. That is the project's largest single expenditure, against 15.441
spent in total.

**The stage-2 soft budget was crossed without the gate firing, and that is recorded as a
departure rather than quietly absorbed.** The cap was 5.0 GPU-hours. The notebook estimated 4.0
from a pre-registered prior of 0.5 GPU-h per arm-seed — an **A100** rate. On the L4 a full
arm-seed cost **1.16**, and stage 2 cost **5.420** of training (5.834 with generation). The gate
did not fire because it checked its estimate against the cap rather than the measured cost.
Thresholds, arms and verdicts are unaffected by construction, and the pre-registration file says
so — but the cap existed so the spend would be a *decision*, and it was not one. The generator now
estimates from each arm's measured seed-42 cost and the report states whether the cap held, pinned
by `test_the_stage2_budget_is_estimated_at_this_gpus_measured_cost`.

## 6.3.8 Two corrections made after the run, and why they are here

Both were found and fixed the same day, and both are recorded in `reports/ablation_m2.md` with
the as-produced file kept alongside.

1. **The table's comparison columns were drawn from the wrong metric.** The notebook at
   `91ddf45` printed the *raw chrF++* paired bootstrap under columns headed
   `delta chrf++_hi | 95% CI | p`, because the generator read `comparison.metrics["chrf++"]`
   there. **No verdict changed** — the verdict column was always computed from chrf++_hi — and the
   three columns in §6.3.3 are now the chrf++_hi comparison from `reports/ablation_m2.json`, which
   was correct all along. Fixed in the generator with a test named for the defect:
   `test_the_report_table_compares_arms_on_the_primary_it_is_headed_with`.
2. **Two different CMI figures per arm.** The table's CMI is the mean over an arm's seeds; the
   epochs curve and the `cmi` field in the JSON were seed 42 only (reference 25.45 vs 25.55;
   `epochs_016` 9.89 vs 10.06; `epochs_1` 20.42 vs 21.29). P1 was judged on the seed-42 values
   and **holds on the means too** (9.89 < 20.42 < 25.45). The generator now uses the mean in both
   places.

**One thing this ablation got right that the November M2 run did not.** Its 15 hypothesis files
(`abl.<arm>.s<seed>.txt`, 197 lines each) were written to the runner's Drive, outside the banked
folder — and were then collected into `results/ablation_20261202T101212Z/hyps/`, so every arm can
be re-scored on any future metric. That is precisely what the committed three-seed M2 of
11 November cannot be (§6.2.2, §6.5.4).
