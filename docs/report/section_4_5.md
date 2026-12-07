# 4.5 First Model Implementation

Linear **298-87**. Written by Waghmare, Sarvesh.

The course requires one of the four models to be trained, fine-tuned or adapted by the team in
298A. That model is **M2: a QLoRA parameter-efficient fine-tune of Qwen2.5-7B-Instruct on
HinGE**, trained on three seeds on an NVIDIA A100 on 11 November 2026. The other three models
(M3 vocabulary extension and its two controls, M4) are 298B work and are scheduled in section 8.

Every number below is read from a committed run record under `runs/`, a scored row in
`results/results.jsonl`, or the recipe file that produced it. Nothing is typed in by hand. The
trainer is `models/train_qlora.py`; the driving notebook is `notebooks/m1_m2_colab.ipynb`,
profile `a100`.

**One thing to state before the numbers.** The primary metric of this project changed on
1 December 2026, from raw chrF++ to **chrF++_hi** (`reports/metric_registration_2026-12-01.md`).
The M2 figures reported here were computed under the old metric, and the generations that
produced them were not retained, so they cannot be re-scored. Section 4.5.6 gives the raw
chrF++ numbers as computed, with their do-nothing floor stated, and points at the only
chrF++_hi measurement of this recipe that exists. Section 6.5 treats that as a finding rather
than a footnote.

## 4.5.1 Architecture

The recipe was fixed in the technology survey (§4.1, Linear 298-66) before any result existed,
because M2 against M3 in 298B has to isolate vocabulary extension and continued pre-training,
and that only works if M2's recipe is held constant. It was not tuned to the test set.

| Component | Setting | Why this and not the obvious alternative |
|---|---|---|
| Base | `Qwen/Qwen2.5-7B-Instruct` | §4.3's comparison; 7.6 B parameters |
| Base quantisation | 4-bit **NF4 with double quantisation** | fits a 7 B base and rank-32 adapters in 40 GB; NF4 is the QLoRA paper's quantile-normal type, not plain int4 |
| Compute precision | bf16 (native; A100 is Ampere) | see the Turing note in §4.5.5 |
| Adapter | LoRA **rank 32, alpha 64, dropout 0.05** | alpha/rank = 2.0 scaling |
| Target modules | **all seven linear projections** — `q_proj`, `k_proj`, `v_proj`, `o_proj`, `gate_proj`, `up_proj`, `down_proj` | attention-only is the common shortcut and underperforms; §6.3's `attn_only` arm measures the cost at **−2.674 chrF++_hi**, paired, three seeds |
| Trainable parameters | **80,740,352 of 7.6 B = 1.06%** | `runs/20261111T215111Z_model2-qlora_seed13.json`, field `metrics.trainable_parameters` |
| Gradient checkpointing | on | trades recompute for activation memory |

The two settings most often got wrong are both pinned here and both later measured in the
ablation: targeting all seven projections rather than attention only, and masking the loss to
the completion (§4.5.2). Neither choice is asserted — §6.3 removes each one and reports the
difference.

## 4.5.2 Training procedure

| Parameter | Value | Source |
|---|---|---|
| Training set | 3,738 examples | `hinge_split_manifest.json`, frozen 3,738 / 468 / 468 |
| Epochs | **3.0** | `config.epochs` in all three run records |
| Optimiser steps | **351 per seed** | `metrics.steps`; 3,738 / 32 = 117 steps per epoch × 3 |
| Effective batch | **32** (per-device 4 × gradient accumulation 8) | `config.effective_batch` |
| Max sequence length | 512, **truncated from the left** | so the completion always survives truncation |
| Learning rate | **2e-4**, cosine schedule, 3% warmup | `config.lr`; `models/train_qlora.py` |
| Loss | **masked to the completion only** | labels before the assistant turn set to −100 |
| Seeds | **13, 42, 1337** | one run record each |

**Why the loss is masked.** The English source appears verbatim in the prompt. Computing loss
over prompt and completion alike — the cheaper default in many SFT scripts — teaches the model
to reproduce the instruction, and M1 already shows that this backbone's failure mode is copying
the English through unchanged. Training on prompt tokens would reward exactly the behaviour M2
exists to fix. §6.3's `loss_full` arm measures this at −0.772 chrF++_hi, one seed, not
significant, so the choice is defended by its reasoning and by the direction of a
single-seed measurement, not by a result.

The trainer refuses to start if any example has no unmasked label left after truncation, and
warns if the effective batch falls outside the 32–64 the recipe fixes. Both guards are covered
by `tests/test_train_qlora.py`.

**Convergence.** Final training loss was **1.4951 / 1.5011 / 1.5004** on seeds 13 / 42 / 1337 —
agreement to within 0.006 across seeds. Wall-clock was 1,545 / 1,552 / 1,502 seconds, about
25.5 minutes per seed.

## 4.5.3 Hyperparameters searched

The learning rate was searched rather than guessed, and the search is recorded in the config
file that carries the outcome (`configs/m2_lora_qwen7b.yaml`, lines 40–51):

| Learning rate | Outcome | Evidence |
|---|---|---|
| **1.0e-4** — the usual LoRA default, and what the file first carried | **NaN training loss by iteration 10.** Initial validation loss is finite at **5.250** and the first reported train loss is already `nan`, so it is the optimiser update that overflows, not the forward pass | `runs/20261110T2*.json` |
| **1.0e-5** | the same 10 iterations take validation loss **5.250 → 3.099** with no instability | kept; used for the MLX run |

80.7 M trainable parameters across all 28 layers on a 4-bit base is enough to overflow at 1e-4
on that setup. Both runs are kept in `runs/` and both appear on the learning-curve figure,
because a search is only evidence if the failed arm is shown.

**The honest limitation of this search, stated rather than buried.** It was run on the
**Apple M4 / MLX laptop setup** — MLX affine 4-bit, batch size 1 — because the GPU allocation
(298-51) was still outstanding. The reported A100 run uses **2e-4**, the §4.1 recipe value, at
effective batch 32 with NF4 double quantisation, and it did **not** diverge. So the search
establishes that 1e-4 is unstable *at batch 1 on MLX 4-bit*; it does not establish that 2e-4 is
optimal at batch 32 on NF4. The recipe value was taken from the survey, not from a search on
the hardware that reported the result. A learning-rate sweep on the A100 recipe is unbudgeted
298B work.

The ablation in §6.3 is the systematic search that was run on the reported recipe: seven arms
over epochs, LoRA rank, target modules, loss masking and checkpoint selection, pre-registered
with a promotion threshold frozen before any arm trained.

## 4.5.4 Learning curves, including the run that diverged

![M2 training curves, including the 1e-4 run that diverged to NaN](../../reports/figures/fig7_training_curves.png)

Generated by `scripts/training_curves.py` from whatever run records exist, so it cannot be
curated — the script draws every curve it finds and labels a diverged run rather than omitting
it. The **1e-4 curve terminates at NaN by iteration 10**; the 1e-5 curve descends from 5.250.

Two further curves are committed and belong with this section:
`reports/figures/fig_ablation_loss_curves.png` (the seven ablation arms) and
`fig_ablation_epochs_curve.png` (the pre-registered epochs sweep).

**What the curves show that the loss numbers do not.** On the MLX run, validation loss
**worsened after iteration 450** while training loss kept falling. The ablation later measured
the same thing on the reported recipe: **every full arm's validation loss bottomed at step 225
of 351** (`reports/ablation_m2.md`). The reported A100 adapters are the step-351 checkpoints.
This is treated as a limitation in §4.5.7, not as an aside.

## 4.5.5 Compute actually consumed

| Item | GPU-hours | Record |
|---|---:|---|
| M2 training, seed 13 | 0.429 | `runs/20261111T215111Z_model2-qlora_seed13.json` |
| M2 training, seed 42 | 0.431 | `runs/20261111T221720Z_model2-qlora_seed42.json` |
| M2 training, seed 1337 | 0.417 | `runs/20261111T224330Z_model2-qlora_seed1337.json` |
| **M2 training, three seeds** | **1.277** | |
| M2 generation and scoring, three seeds | 0.099 | `runs/20261111T23*.json` |
| M1 zero-shot and 5-shot, three seeds each | 0.132 | `runs/20261111T2141*–2149*.json` |
| **The whole reported A100 session** | **1.508** | |

Hardware: **NVIDIA A100-SXM4-40GB**, CUDA 13.0, one GPU, torch 2.14.1+cu130,
transformers 4.57.6, peft 0.17.1, bitsandbytes 0.50.2 — recorded in every run record's
`environment` block, not in prose.

**Against the budget.** `python scripts/run_summary.py` reads every record under `runs/` and
reports, as of today, **15.441 GPU-hours spent of the 165-hour cap** (145 training + 20
inference, the split fixed by 298-72). M2's training is 1.277 of that, 8.3%. The largest single
consumer is not M2 but the seven-arm ablation of 2 December, **11.613 GPU-hours** on an
NVIDIA L4.

**One budget finding this section should not hide.** The same command reports a forward
projection of **169.44 GPU-hours against the 165-hour cap**, which looks like a 4.44-hour
overrun. It should not be quoted that way: the projection adds the 15.441 spent to the full 154
of 298-72 allocation, and that allocation still reserves 2 hours for M1 and 25 for M2 — work
finished in November — because **every run is booked as `pre-contract`, "spent; not an arm",
and the M1 and M2 arm rows both read 0.000 spent.** The hours are counted twice. What is solid
is the spend itself, 15.441 of 165, and that the ablation's 11.613 of it was never in the
298-72 plan. §6.5.5 treats the attribution defect as the finding and §8 carries the fix.

**A precision note worth keeping.** An early T4 run of 22 October recorded `bf16`. A T4 is
Turing and has no bf16 silicon; `torch.cuda.is_bf16_supported()` counts emulated support by
default and answered True, so training went through a software path and thirty steps of a 0.5 B
model took 301 seconds. The trainer now asks for native support only and falls back to fp16 on
Turing. A later T4 row that still reads `bf16` means that fix has regressed.

## 4.5.6 Results

Three seeds, 197 HinGE test sources, 468 references, multi-reference scoring.
From `results/results.jsonl`, **rows 9–11** — the systems named `M1 0shot
Qwen/Qwen2.5-7B-Instruct`, `M1 5shot Qwen/Qwen2.5-7B-Instruct` and `M2 QLoRA NF4
Qwen/Qwen2.5-7B-Instruct`, each with `n_seeds: 3` and `n_lines: 197`.

That file also holds six **smoke** rows, and they are labelled as such in the `system` field
(`[SMOKE, NOT REPORTABLE]` / `SMOKE, NOT REPORTABLE`: 48 synthetic lines on a Qwen2.5-0.5B
stand-in, kept as evidence that §4.4's metrics were committed before any real result existed).
They are not quoted anywhere in this report. §7's audit flags the mixture; read the `system`
field before quoting any row.

| Metric | M1 0-shot (3 seeds) | M1 5-shot (3 seeds) | **M2 QLoRA NF4 (3 seeds)** |
|---|---:|---:|---:|
| raw chrF++ | 40.666 ± 0.000 | 38.474 ± 1.004 | **51.683 ± 1.154** |
| raw chrF++ 95% CI | [38.565, 42.962] | [36.662, 40.336] | [49.641, 53.730] |
| chrF++ normalised | 41.796 ± 0.000 | 39.436 ± 1.017 | 52.948 ± 1.043 |
| BLEU | 23.120 ± 0.000 | 16.110 ± 1.829 | 38.749 ± 1.287 |
| ROUGE-L | 0.416 ± 0.000 | 0.362 ± 0.021 | 0.506 ± 0.012 |
| WER (lower better) | 0.750 ± 0.000 | 0.824 ± 0.020 | 0.639 ± 0.023 |
| Devanagari-bearing outputs of 197 | 3 | — | **0 on every seed** |

**+11.017 raw chrF++ from M1 to M2**, with 95% intervals that do not overlap: M1 tops out at
42.962, M2 starts at 49.641.

**Read that number with its floor.** On this test set the English source submitted unchanged
scores **62.15** raw chrF++ and a human translator scores **33.90**
(`reports/metric_registration_2026-12-01.md`). Raw chrF++ on HinGE ranks English retention, so
+11.017 is a retention effect as much as a quality effect, and M2's 51.683 is below the
do-nothing floor. This is why the primary metric was replaced; §6.5 quantifies it.

**The result that survives the metric change** is the code-mixing comparison, which was
committed as a second metric family in §4.4 *before* any result existed:

| Code-mixing metric | Human references | M1 0-shot | **M2, 3 seeds** | M2 − human |
|---|---:|---:|---:|---:|
| CMI | 25.860 | 22.707 | **24.782** ± 0.42 | −1.078 |
| % of sentences mixed | 85.47 | 70.05 | **86.80** ± 0.00 | +1.33 |
| Switch-point fraction | 0.2366 | 0.3063 | **0.2446** ± 0.004 | +0.008 |
| M-index | 0.6956 | 0.9228 | **0.6918** ± 0.024 | −0.004 |

M2 lands essentially on the human target on every code-mixing measure — M-index within 0.004,
switch-point fraction within 0.008. That is not surface agreement with the references; it is
the code-switching behaviour the references exhibit. **Devanagari leakage is eliminated
outright**, 3 of 197 down to 0 on all three seeds, which matters for a project targeting
Romanised Hinglish and is invisible to every quality metric in the table above.

**The only chrF++_hi measurement of this recipe.** The 11 November adapters' generations were
not retained, so M2 as reported cannot be scored on the current primary. The ablation's
`reference` arm re-runs this recipe at three seeds on an L4 and scores **19.832 ± 0.224
chrF++_hi**, against a human CEILING anchor of 24.311 and a SHUFFLE anchor of 9.416
(`reports/ablation_m2.md`). That is the number to cite for M2 on the current metric, with the
hardware difference stated.

## 4.5.7 Limitations

Stated here rather than waiting to be asked.

1. **The reported model has never been scored on its own primary metric.** The notebook's
   collection cell zipped run records and scores but not the generated outputs
   (`out/m2.*.txt`), and they died with the Colab runtime. Those outputs are the primary
   artefact: every number in §4.5.6 derives from them, and they cannot be re-examined or
   re-scored. The ablation's reference arm now stands in, on different hardware. The ablation
   generator was fixed to bank its 15 hypothesis files
   (`results/ablation_20261202T101212Z/hyps/`), so the defect is closed going forward, but it
   is not closed retrospectively for M2.
2. **No paired bootstrap on the reported run.** +11.017 is a difference of means with
   non-overlapping per-system intervals, not a paired test over test items. The harness
   supports it (`evaluation/run_eval.py --vs-hyp`), the notebook did not call it, and it needs
   the generations in (1).
3. **Checkpoint selection was not validated.** No validation loss was computed during the
   A100 run, so nothing defends the step-351 adapter. The trainer supports it
   (`--dev`, `--eval-steps`); the notebook did not use it. The concern is measured, not
   speculative: the ablation found every full arm's validation loss bottomed at **step 225 of
   351**, and the `load_best` arm scored **+0.978 chrF++_hi** above the reference — one seed,
   0.022 under the pre-registered promotion threshold of 1.0, so not a finding, but the
   direction is consistent.
4. **M1 0-shot's ± 0.000 is not stability.** Decoding is greedy, so the seed cannot change the
   output and all three seeds produced identical text. Read it as "seed is inapplicable here".
   Three seeds of M1 0-shot was structurally redundant compute.
5. **The learning-rate search is on different hardware than the result** (§4.5.3).
6. **One corpus, one register, one language pair.** Everything here is HinGE Hindi–English,
   whose English side is administrative and encyclopaedic. Conversational Hinglish — where real
   code-switching is densest — is essentially absent from training. §6.4 and §6.5 state the
   deployment limit this implies.
