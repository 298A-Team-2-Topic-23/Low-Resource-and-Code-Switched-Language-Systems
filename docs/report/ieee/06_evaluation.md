## A. Evaluation Harness

One command produces a scored run on the frozen splits:
`python evaluation/run_eval.py --hyp <file> --ref-jsonl <refs> --out results.jsonl`.
It writes one JSON line per run carrying the metric values, the anchors, the
decision-rule verdict, the seed, the commit and the split-manifest SHA-256, so a
number in this report traces back to the configuration that produced it.

Two properties are worth marks rather than description. **The decision rule is a
constant beside the numbers it judges**, so a reported figure and the rule that
judged it cannot drift apart. And **the anchors are a validity test**: the
primary metric is accepted only if CEILING > SHUFFLE, which is what caught the
defect in §VI-E.

One caveat applies to reading the results file: it mixes labelled smoke rows
with reportable ones, and the `system` field must be read before quoting any row.

## B. Benchmark Results

!TABLE Benchmark Results on the Frozen HinGE Test Split (197 Sources)
| System | raw chrF++ | Seeds | chrF++_hi | Hardware |
|---|---|---|---|---|
| **FLOOR** — English untouched | **62.149** | — | **0.000** | — |
| M1 zero-shot | 40.666 ± 0.000 | 1 (greedy) | *not scored* | A100 |
| M1 five-shot | 38.474 | 1 | *not scored* | A100 |
| **M2 QLoRA** | **51.683** | **3** | *not scored* | A100 |
| Human reference | 33.90 | — | **24.311** | — |
| SHUFFLE anchor | — | — | 9.416 | — |
| **mBART baseline** | **not run** | — | — | §IV-F |

Five things this table states rather than hides. **Every number must be read
against the 62.149 floor** — M2 is 10.5 points *below* submitting the English
unchanged. **M1's ± 0.000 is greedy decoding, not stability.** **Few-shot makes
M1 worse** on every metric, which is why zero-shot is the honest baseline. **The
`chrF++_hi` column is empty for the three reported rows and cannot be filled**:
those runs were scored before the metric change and their generations were not
retained. And **there is no reproduced baseline row**; it is present and empty,
pointing at §IV-F.

!TABLE Secondary Metrics, M1 Zero-Shot Versus M2 QLoRA
| Metric | M1 | M2 | Direction |
|---|---|---|---|
| Mean CMI | 15.53 | **26.35** | Toward corpus mean 25.34 |
| Canonical spelling rate | 0.8816 | **0.9394** | Higher is better |
| Outputs containing Devanagari | **3 / 197** | **0 / 197** | FR-1 gate: M2 passes |
| Verbatim copies of the source | 38 / 197 (19.3%) | 45 / 197 (**22.8%**) | **Worse** |
| M-index vs human references | — | within **0.004** | — |
| Switch-point fraction vs references | — | within **0.008** | — |

Read together these rows describe a model that is better at the task and worse
at refusing to do it: when M2 generates, it generates markedly better-mixed
Hinglish than M1, and it also returns the input untouched slightly more often.
A single aggregate score cannot express that, which is the argument for
reporting the copy rate as a first-class metric rather than a diagnostic.

The result that survives the metric change is code-mixing behaviour. M2 lands
within **0.004 M-index** and **0.008 switch-point fraction** of the human
references, raises mean CMI from 15.53 to **26.35** against a corpus mean of
25.34, raises canonical spelling rate from 0.8816 to **0.9394**, and reduces
Devanagari leakage from **3/197 to 0/197 on every seed** — satisfying FR-1.

## C. Ablation

Seven arms on an L4, with both hypotheses and the decision rule frozen before
any arm ran. Both pre-registered predictions were **supported**.

!FIG reports/figures/fig_ablation_loss_curves.png | Ablation training and validation loss across the seven arms.

!TABLE Ablation Arms and Verdicts Under the Pre-Registered Rule
| Arm | Intervention | Verdict |
|---|---|---|
| Reference | M2 recipe | — |
| `epochs_016` | Longer training | **Worse on primary** (§VI-E) |
| `rank_16` / `rank_64` | LoRA capacity | Unmeasured (one seed) |
| `lr_1e4` | Lower learning rate | Unmeasured (one seed) |
| `no_mask` | Loss not masked to completion | Unmeasured (one seed) |
| `load_best` | Promote best-validation checkpoint | **Missed promotion by 0.022** |

**The null results are reported as unmeasured, not as null.** Three arms ran at
one seed, so the rule declines to judge them and `meets_success_bar` returns
`None`. "Measured once" is not "no effect", and reporting it as the latter would
be the easiest and least honest result in this document.

!FIG reports/figures/fig_ablation_epochs_curve.png | The epochs arm. Longer training improves surface metrics while losing the primary metric.

`load_best` found exactly what it was built to probe: **every full arm's
validation loss bottomed at step 225 of 351**, yet the reported adapters are the
step-351 checkpoints. We are reporting a checkpoint we have evidence against and
a better one we cannot claim, because the promotion criterion missed by 0.022.

One governance note: the stage-2 soft budget was crossed without the gate firing
— a 5.0-hour cap, 4.0 estimated from an A100 prior, **5.420 actual** on an L4.

## D. Failure Study

One hundred outputs — 50 from M1, 50 from M2 — were coded blind against a
taxonomy fixed on 11/09, before any output existed. System names were hidden and
the key was opened only by the summarizing script.

!TABLE Failure Rates by Category (n = 50 per System)
| Category | M1 | M2 | M1 − M2 (95% CI) |
|---|---|---|---|
| Switching | **0.52** | **0.28** | **+0.24 [0.04, 0.44]** |
| Adequacy | 0.34 | **0.56** | **−0.22 [−0.38, −0.04]** |
| Script (Devanagari) | 0.06 | **0.00** | +0.06 [0.00, 0.14] |
| Spelling | 0.08 | 0.04 | +0.04 [−0.06, 0.14] |
| Fluency | 0.56 | 0.52 | +0.04 [−0.14, 0.24] |
| **Acceptable overall** | **0.04** | **0.16** | — |

**The three largest causes, and what we would do about each.** *Adequacy*
dominates M2 at 0.56 and is its one significant regression: in 15 of 28 cases
the error is a single identifiable Hindi word, which suggests a lexically
targeted fix — constrained decoding over the variant lexicon — rather than more
training. *Switching* dominates M1 at 0.52, mostly as failure to switch at all;
adaptation already halves it. *Fluency* is high for both and is the category
least separable from adequacy by one coder, which is precisely why agreement
matters.

**Conditions under which this system should not be used.** Outside the
encyclopedic register it was trained on (§V-C), on inputs that are not English,
or anywhere a Devanagari leak is unacceptable without an output filter — M1
leaks on 6% of coded outputs.

**Limit of this study, stated.** One coder, and agreement is **not measured**:
the 30-row overlap sheet is generated and uncoded, so every count here is one
person's judgement and the adequacy/fluency boundary in particular is
unvalidated.

## E. Where the System Loses

This section is the project's principal finding, and it is a loss.

**The metric inversion.** Our pre-registered primary metric, raw chrF++, ranked
the untouched English source at **62.149** — above M2 at 51.683 and far above a
human translator at 33.90. The metric was rewarding *English retention*, not
translation quality. It was detected by the tokenizer study on 12/01, not by
inspection of model outputs.

**The repair, and its cost.** We registered chrF++_hi, which masks
source-retained tokens before scoring so untouched English scores **0 by
construction**, together with a validity rule committed *before* anything was
rescored: accept only if CEILING > SHUFFLE. On HinGE that is **24.311 > 9.416**,
so the metric was accepted. The cost is permanent: the three reported A100 runs
were scored without retaining generations, so their chrF++_hi column can never
be filled.

**The inversion, demonstrated.** The `epochs_016` arm beats the reference on
**all five surface metrics** — raw chrF++ **+5.390**, BLEU **+17.219**, plus
ROUGE-L, TER and WER — while **losing chrF++_hi by 13.293**, CI
**[−14.938, −11.619]**, p **1.0000**. It wins by keeping more English. A team
reading only the surface metrics would have promoted it.

**Measured copying.** 19.3% of M1's outputs and **22.8%** of M2's are verbatim
copies of the English source. Adaptation made copying slightly *more* frequent
while making the non-copied outputs substantially better mixed — a trade the
aggregate scores conceal entirely.

**Where we are worse than doing nothing.** On raw chrF++, every system we built
scores below the 62.149 floor. On adequacy, M2 is significantly worse than the
untrained M1. And the headline success criterion AI-1 cannot be evaluated at
all, because it was defined on an evaluation set that holds 0 of 800 items.
