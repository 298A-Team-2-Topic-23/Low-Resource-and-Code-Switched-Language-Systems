# 6.5 Where the System Loses

Linear **298-88**. Written by Waghmare, Sarvesh.

This section reports the project's losses with numbers attached. Four of them are substantial:
the primary metric was measuring the wrong thing and had to be replaced; every surface metric
the project reported in Workbook 2 prefers a model that barely trained; both models hand back
the English source unchanged on about one sentence in five; and the generations behind the
headline result no longer exist. Each is quantified below, with the artifact it comes from.

## 6.5.1 The primary metric was ranking English retention, not translation

On 1 December 2026 the tokenizer root-cause study scored the English test sources, submitted
**completely unchanged**, against the HinGE references on the project's then-primary metric
(`results/tokenizer_study_20261201T102501Z/`, 197 sources, multi-reference, commit `dea541c`):

| System | raw chrF++ | exact copies of the source / 197 | CMI | copy rate |
|---|---:|---:|---:|---:|
| **English source, untouched — do nothing at all** | **62.15** | 197 | 0.0 | 1.00 |
| Gemma-2-9B zero-shot | 53.87 | 49 | 13.6 | 0.25 |
| **M2 QLoRA, the project's reported model, 3 seeds** | **51.68** | — | 24.8 | — |
| Qwen2.5-7B zero-shot | 46.70 | 29 | 19.2 | 0.15 |
| BLOOMZ-7b1 zero-shot | 34.11 | 79 | 6.4 | 0.40 |
| **a human translator** | **33.90** | — | 26.0 | — |
| Llama-3.1-8B zero-shot | 33.68 | 3 | 25.5 | 0.02 |

**Doing nothing beats every system by at least 8.3 points, beats the project's own reported
result by 10.5, and beats a human translator by 28.3.** The backbone that code-mixes most like a
human (Llama, CMI 25.5 against the human 26.0) scores **lowest of all seven rows**. The backbone
that returns the English unchanged a quarter of the time scores highest among the systems.

The mechanism is not mysterious. HinGE's references retain long English spans, so character-n-gram
overlap with them is maximised by leaving the English alone. On this corpus raw chrF++ ranked
**English retention**. The project's own harness had already reached that conclusion from its
anchors (`evaluation/run_eval.py`, commit 693a9b6) and instructed readers to rank on the
code-mixing metrics instead — but a metric that must be read against anchors, with the ranking
taken from elsewhere, is not a primary metric.

**What was done about it.** chrF++_hi was registered on 1 December
(`reports/metric_registration_2026-12-01.md`): chrF++ computed after every token retained from
the English source is masked out of hypothesis and references alike, using the same rule-based
tagger that already scores CMI. The registration was committed **before any system was scored on
the replacement**, carries its own rejection rule, and names the floor it creates: the English
source submitted unchanged scores **0.00 by construction**. Re-scored:

| System | chrF++_hi | 95% CI | raw chrF++ | produced tokens / output | share retained from source |
|---|---:|---|---:|---:|---:|
| **a human translator (CEILING, n=194)** | **24.31** | | 33.90 | 7.1 | 0.49 |
| Llama-3.1-8B zero-shot | 22.21 | [20.94, 23.54] | 33.68 | 12.1 | 0.23 |
| Qwen2.5-7B zero-shot | 13.32 | [11.87, 14.71] | 46.70 | 8.0 | 0.48 |
| M1 zero-shot (MLX, 10 Nov) | 12.91 | [11.22, 14.64] | 43.27 | 8.4 | 0.45 |
| Gemma-2-9B zero-shot | 9.83 | [7.83, 11.84] | 53.87 | 3.1 | 0.71 |
| **a human translating the wrong sentence (SHUFFLE)** | **9.42** | | 11.00 | | |
| M2 LoRA it500 seed 42 — the one M2 file in the repository | 8.15 | [6.63, 9.80] | 57.81 | 2.9 | 0.76 |
| BLOOMZ-7b1 zero-shot | 6.76 | [5.97, 7.48] | 34.12 | 8.6 | 0.43 |
| **English source, untouched (FLOOR)** | **0.00** | | 62.15 | 0.0 | 1.00 |

The ranking **inverts end to end**. Raw chrF++ put Gemma first among zero-shot backbones and
Llama last; on what was actually produced, Llama is within 2.1 points of a human and Gemma sits
0.4 above the shuffle anchor. Gemma produces 3.1 Hindi tokens per sentence and retains 71% of the
English; Llama produces 12.1 and retains 23%.

**The metric replacement passes its own validity rule, which was written before the outcome was
known.** CEILING 24.31 against SHUFFLE 9.42 — a human translating the right sentence beats a
human translating the wrong one by 14.9 points, so the metric separates content from
Hindi-ness. Coverage 197 of 197. Had CEILING failed to beat SHUFFLE, the registration committed
to reporting that in place of a ranking.

**Three losses the project has to own here, not three it gets to claim credit for.**

1. Every raw chrF++ figure in Workbook 2, including the headline **+11.017 M1 → M2**, is a
   retention effect as much as a quality effect, and must be read against a 62.15 floor.
2. **One M2 generation file exists in the repository and it scores below the shuffle anchor.**
   `results/m2.s42.test.txt` — run A, the undertrained MLX it500 run — scores 8.15 against the
   shuffle's 9.42. It retains 76% of the English, produces 2.9 tokens per sentence against the
   human 7.1, and only 4% of its tokens are Hindi content words against the human 25%: it
   decorates copied English with Hindi function words. Raw chrF++ paid it **57.81**, the
   second-highest score in the whole study.
3. **A registered hypothesis verdict reverses direction.** Across the four study backbones,
   Spearman ρ(spelling-variant burden, quality) moves from **−0.8 on raw chrF++ to +0.8 on
   chrF++_hi**, and ρ(per-byte NLL, quality) from **+0.4 to −1.0**. On produced material the
   backbone that models Hinglish text best translates into it best, and tokenizer burden does
   not predict quality in the direction H2 claimed. This is n = 4 and computed after the metric
   was chosen, so it is reported as exploratory; the registered H2 verdict stands as computed.
   But the project can no longer claim the mechanism it set out to demonstrate.

## 6.5.2 Every surface metric prefers the arm that barely trained

The inversion is not a property of chrF++ alone. The seven-arm ablation of 2 December
(`reports/ablation_m2.md`, NVIDIA L4, pre-registered, promotion threshold 1.0 frozen before any
arm ran) includes an arm trained for **0.16 epochs** instead of 3. Against the reference arm —
the full M2 recipe at three seeds:

| Metric | `reference` (3 epochs) | `epochs_016` (0.16 epochs) | Which arm the metric prefers |
|---|---:|---:|---|
| **chrF++_hi** (current primary) | **19.832 ± 0.224** | 6.538 ± 0.473 | reference, by **13.293 paired** |
| raw chrF++ (Workbook 2's primary) | 51.809 ± 0.627 | **57.199 ± 0.716** | *undertrained, by 5.390* |
| BLEU | 40.114 ± 0.061 | **57.333 ± 2.028** | *undertrained, by 17.219* |
| ROUGE-L | 0.508 ± 0.002 | **0.569 ± 0.009** | *undertrained* |
| TER (lower better) | 64.123 ± 0.579 | **58.156 ± 3.982** | *undertrained* |
| WER (lower better) | 0.627 ± 0.007 | **0.571 ± 0.040** | *undertrained* |
| CMI (human target 25.86) | **25.45** | 9.89 | reference |
| Switch-point fraction (target 0.2366) | **0.2441** | 0.1085 | reference |
| M-index (target 0.6956) | **0.6940** | 0.2488 | reference |

**All five surface metrics the project computed prefer the model that trained for one sixth of
an epoch.** Only the masked primary and the three code-mixing measures prefer the model that
actually learned to code-switch. The paired bootstrap on chrF++_hi gives
**−13.293, 95% CI [−14.938, −11.619], p 1.0000** — the clearest verdict in the entire ablation,
and it points the opposite way from BLEU's +17.219.

This single row is the strongest evidence in the project for its evaluation design, and the
strongest indictment of its first choice of primary metric. It is also the controlled version of
a contrast the November comparison could only observe: runs A and B differed in quantisation,
framework and precision as well as training length, so that comparison was *consistent with* the
mechanism rather than a demonstration of it. The ablation changes training length and nothing
else.

## 6.5.3 Both models hand back the English source unchanged

Measured by `scripts/copy_rate.py` against the frozen test split
(`data/sft/hinge/test_references.jsonl`, 197 sources), counting an output as a copy when it
matches its English source after case, whitespace and terminal-punctuation normalisation. The
rule is pinned by `tests/test_copy_rate.py`, so the figures below regenerate from a clean
clone with `python scripts/copy_rate.py`:

| Hypothesis file | Exact copies of the source | Rate |
|---|---:|---:|
| `results/m1.test.txt` — M1 zero-shot | **38 of 197** | **19.3%** |
| `results/m2.s42.test.txt` — M2 (run A, it500) | **45 of 197** | **22.8%** |

**About one sentence in five comes back untranslated, and fine-tuning made it slightly worse on
the file available.** For a system whose purpose is English → Romanised Hinglish generation this
is the most direct failure there is, and before the metric change it was almost entirely
invisible: raw chrF++ scores a perfect copy at the 62.15 floor, which is the best score in the
study. On chrF++_hi a perfect copy scores 0.00.

The same behaviour at the backbone level: of the four study backbones, Gemma-2-9B returned
**49 of 197** sources unchanged (25%) and BLOOMZ-7b1 **79 of 197** (40%). Llama-3.1-8B returned
**3** (1.5%) — and scored lowest on raw chrF++ for it.

Three caveats, so this is not read as more than it is. The rule counts verbatim hand-backs
only — a copy with a Hindi word appended is not counted, and the test suite pins that case
deliberately — so these are **lower bounds** on copying, not exact failure counts. The M2 file is run A, the undertrained MLX run, not the reported
three-epoch model — whose outputs no longer exist (§6.5.4), so the equivalent figure for the
reported model **cannot be computed**. §6.4's coded failure study is the systematic treatment;
this is the headline count.

## 6.5.4 The headline result's generations no longer exist

The 11 November notebook's collection cell zipped run records and scores but **not** the
generated outputs. They died with the Colab runtime
(`reports/m1_m2_comparison.md`, §6, "Known gap in the evidence chain"). The consequences are
concrete, not procedural:

| What cannot be done | Why it matters |
|---|---|
| Re-score M2 as reported on chrF++_hi | **the project's reported model has never been scored on the metric it is now judged by** |
| Run the paired bootstrap for +11.017 | the headline is a difference of means, not a paired test over test items |
| Re-read the outputs | the qualitative mechanism claim in §4.5.6 came from outputs that no longer exist |
| Measure its copy rate | §6.5.3 can only report run A |

The nearest available substitute is the ablation's `reference` arm: the same recipe, three
seeds, **19.832 ± 0.224 chrF++_hi** — but on an L4 rather than an A100, so it is a re-run and
not the reported artifact. The defect is closed going forward: the ablation banks all 15
hypothesis files under `results/ablation_20261202T101212Z/hyps/` precisely so its arms can be
re-scored on any future metric, "which the committed three-seed M2 of 2026-11-11 could not be".
It is not closed retrospectively.

## 6.5.5 Where M2 still loses when it wins

Even taking the result at its best, three things do not go the project's way.

- **Checkpoint selection is unvalidated and probably wrong.** No validation loss was computed
  during the reported run, so nothing defends the step-351 adapter. The ablation measured that
  **every full arm's validation loss bottomed at step 225 of 351**, and the `load_best` arm
  scored **+0.978 chrF++_hi** above the reference — one seed, and 0.022 below the pre-registered
  promotion threshold of 1.0, so it is explicitly *not* a finding. The project is reporting a
  checkpoint it has evidence against and a better one it is not entitled to claim.
- **Four of seven ablation arms are null results, and three of those cannot be given a verdict.**
  `rank8` (−0.938, p 0.911), `loss_full` (−0.772, p 0.829) and `load_best` (+0.978, p 0.139) all
  ran at **one seed**, so they carry no spread and the pre-registered rule declines to judge
  them. Only `epochs_016`, `epochs_1` and `attn_only` ran at three. Reducing LoRA rank from 32 to
  8 and dropping completion-only loss masking both look like they change almost nothing — which
  would be a genuine finding about where the method's value sits, and the project cannot claim it
  because it did not buy the seeds.
- **The compute ledger cannot currently answer whether the project is over its cap, and that is
  the finding.** `python scripts/run_summary.py` reports **15.441 GPU-hours spent of 165** and a
  forward projection of **169.44 against the 165 cap — over by 4.44.** But that projection is
  not trustworthy, and the reason is visible in the same output: every one of the 15.441 hours
  is classified **`pre-contract` — "spent; not an arm"** — while the `M1` and `M2` arm rows both
  still read **0.000 spent** against allocations of 2 and 25. M1 and M2 were trained and scored
  in November, so those hours exist twice in the projection: once in the 15.441 actually spent,
  and again inside the 154 of allocation that still reserves 27 for work already done.

  **So §8.3 and this section are not in conflict, and neither figure should be quoted alone.**
  §8.3's **154 against 165, 11 hours of reserve** is the 298-72 allocation across all eight arms
  (M1 2, M2 25, baseline 15, M3 36, Control A 20, Control B 11, M4 25, inference 20), of which
  its build-order table lists the 127 still to run. `run_summary.py` adds 15.441 to that 154
  without deducting what the spend already covers. The arithmetic is right in both places; the
  **attribution** is wrong, because no run record is booked against an arm.

  What can be said without the ledger: **15.441 GPU-hours have been spent of a 165-hour cap**,
  the largest single consumer is the seven-arm ablation at **11.613**, and that ablation was not
  in the 298-72 plan at all — it is genuinely unbudgeted work, and it is the work §6.5.2 builds
  its central finding on. Whether the total plan still fits inside 165 depends on a decision
  nobody has made: whether the cap covers hours already spent. **Fixing the attribution so
  `run_summary.py` charges each run to its arm is 298B's first budget action**, and until then
  this report quotes the spend (15.441) and the allocation (154) separately rather than a
  projection that mixes them.
  Neither number is wrong; the project has simply never decided which accounting the 165 cap
  refers to, and the two sections of this report were written from the two different answers.
  **Deciding that is 298B's first budget action**, and until it is decided the honest statement
  is the conservative one: counting everything spent and everything planned, the project is
  4.44 GPU-hours over a cap it set itself, and the overrun is the ablation — which was worth
  running, and which §6.5.2 uses as its central finding.

## 6.5.6 Known gaps, named

| Gap | Current state | Where it is carried |
|---|---|---|
| mBART baseline | **never run.** No results rows, no run records; `docs/baseline/gahoi_reproduction.md` §5 says "Not run yet: no GPU was available to this work" | §4.6 as a documented non-reproduction; §8 at 15 GPU-hours |
| M3, M4 and the two controls | never trained | on plan — §8, 92 GPU-hours |
| Gold annotation set | **0 of 800 items** | §8; the inter-annotator agreement study depends on it |
| Tagger coverage | ~32% of tokens unresolved, disproportionately the rare and unusually-spelled ones | §6.4 — a spelling-error category is hardest to count exactly where it matters most |
| Deployment | local only; `make demo` on `127.0.0.1:8000`, no cloud URL | §5.2 |
| Register coverage | one corpus, one register. HinGE's English is administrative and encyclopaedic; conversational Hinglish is essentially absent | below |

**The deployment limit this implies.** The system is trained on one corpus of one register. It
should not be used on chat or social text — which is precisely where real code-switching is
densest and where a Hinglish generator would actually be deployed. That is not a hedge; it
follows from the training distribution, and no result in this report speaks to that domain.

## 6.5.7 What the losses are worth

The most defensible claim in this report is not a score. It is that the project's two metric
families were committed in §4.4 **before any result existed**, that they disagreed, and that the
disagreement was traced to its cause, documented with its provenance, and resolved by replacing
the primary metric with one that carries its own rejection rule — rather than by reporting the
number that flattered the work. Raw chrF++ alone would have let this report claim "M2 learned to
code-switch" at +11.017, from a model scoring 10.5 points below doing nothing.

Nothing in this section was found by a reviewer. All of it was found by the project's own
anchors, its own ablation and its own audit, and each finding is committed with the date it was
found.
