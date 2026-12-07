## A. Model Proposals

Six configurations are specified, of which one was built in 298A. All share a
backbone, a frozen benchmark and one decision rule, so differences between them
are attributable to the intervention rather than to setup.

!TABLE The Six Proposed Configurations
| ID | Configuration | Input → output | Core mechanism | Semester |
|---|---|---|---|---|
| **M1** | Zero-shot baseline | En → Hinglish | Prompted Qwen2.5-7B, greedy, no training | 298A |
| **M2** | **QLoRA adaptation** | En → Hinglish | 4-bit NF4 base; LoRA r=32 on 7 projections | **298A, built** |
| **M3** | Vocabulary extension + CPT | En → Hinglish | Add *K* romanized-Hindi tokens, then continued pre-training | 298B |
| **Control A** | CPT, original tokenizer | En → Hinglish | M3's compute **without** vocabulary change | 298B |
| **Control B** | Extended M2 | En → Hinglish | Each M2 seed resumed to M3's step count | 298B |
| **M4** | Synthetic augmentation | En → Hinglish | M3 + filtered synthetic code-mixed data | 298B |

**Why M2 first.** The course requires the first model to be trained or adapted,
which a prompted backbone is not. M2 is also the cheapest configuration that
produces a reusable artifact: a separable adapter, which makes the seven-arm
ablation in §VI-C affordable at 11.613 GPU-hours.

**The controls are the design contribution.** M3 changes two things at once —
the vocabulary *and* the extra compute spent on continued pre-training. On its
own, a gain from M3 is uninterpretable. Control A spends M3's compute without
touching the vocabulary; Control B gives M2 the same additional steps. The
three together isolate *vocabulary* as a cause. Specifying controls before
running the arm is the part we would defend as improved practice over the
single-arm comparisons common in this literature.

**Mechanism in brief.** M2 freezes the quantized backbone and trains rank-32
adapters on `q,k,v,o,gate,up,down` projections — **80,740,352 trainable
parameters, 1.06% of the model** — with the loss masked to the completion so
the prompt is never trained on. M3 follows [23] and [9]: extend the tokenizer
with romanized-Hindi units to cut the 1.832-token variant burden measured in
§III-F, then continue pre-training so the new embeddings acquire meaning.

## B. Model Supports

!FIG reports/figures/fig4_2_1_platform.png | Platform architecture. Where each component runs across laptop, hosted GPU and CI.

!FIG reports/figures/fig4_2_2_ml_dataflow.png | Machine-learning data flow, from frozen splits through adaptation to scored runs.

!FIG reports/figures/fig4_2_3_components.png | Component view. Responsibilities and interfaces between the pipeline, model, evaluation and serving layers.

!TABLE Environment and Tooling per Configuration
| Concern | 298A (M1, M2) | 298B (M3, M4, controls) |
|---|---|---|
| Hardware | A100-SXM4-40GB, hosted | A100 / L4 class |
| Quantization | 4-bit NF4, double quantization | Same; embeddings in higher precision |
| Libraries | PyTorch, PEFT, `bitsandbytes`, Transformers | + tokenizers for vocabulary surgery |
| Laptop path | MLX 4-bit, Apple Silicon | Same |
| Tracking | `common/run_contract.py` → `run.json` | Same |
| Evaluation | `evaluation/run_eval.py` | Same |

Two environment facts shaped the project. **The full training stack cannot
install on the team's machines** — `bitsandbytes` ships no Apple-arm64 wheel —
so training is Linux + CUDA only, and a separate 4-bit MLX path exists purely so
the prototype can be demonstrated without a GPU. And every run writes a
contract recording seed, commit, split-manifest SHA-256, tokenizer,
hyperparameters, GPU-hours and peak memory, which is what makes §VII's claims
checkable rather than asserted.

## C. Model Comparison and Justification

!TABLE Comparison of Configurations: Approach, Strengths, Limitations
| Model | Approach class | Targeted problem | Strengths | Limitations |
|---|---|---|---|---|
| M1 | Prompting | Reference point | Zero cost; no training variance | Not a built model; copies input 19.3% of the time |
| **M2** | Parameter-efficient deep learning | Does adaptation help at all? | 1.06% trainable; separable adapter; cheap ablation | Cannot change fertility; inherits tokenizer burden |
| M3 | Representation learning | Is the tokenizer the bottleneck? | Directly reduces the 1.832 burden | New embeddings need CPT; costliest arm (36 h) |
| Control A | Ablation control | Is it vocabulary or compute? | Makes M3 interpretable | Step-matched cost may reach 36 h |
| Control B | Ablation control | Is it vocabulary or more steps? | Reuses banked M2 seeds | Needs resume-from-adapter support |
| M4 | Data-centric | Does more code-mixed data help? | Addresses scarcity directly | Synthetic quality unverified; needs a filter gate |
| mBART [6] | Published baseline | Is our harness calibrated? | External reference point | **Not reproducible** (§IV-F) |

**Justification.** M2 is justified by cost-to-information ratio: it is the only
configuration that answers "does adaptation help?" inside the budget, and it
yields an artifact the ablation can dissect. M3 is justified by measurement —
the variant burden is real and quantified, not assumed. The controls are
justified by attribution, as above. M4 is justified by scarcity but deliberately
sequenced **last**, because adding synthetic data before the vocabulary question
is settled would confound the two explanations the project exists to separate.

mBART was chosen as the baseline for being the published system closest to our
task with a specific reported number. That choice is now partly invalidated —
not by the model, but by the reproducibility of the paper around it.

## D. Model Evaluation Methods

Metrics were fixed at Team Meeting 1, **before any results existed**, and
recorded with the commit that fixed them.

!TABLE Evaluation Metrics, Purpose and Justification
| Metric | Role | Why it is appropriate |
|---|---|---|
| **chrF++** [13] | Primary *(superseded)* | Character n-grams give partial credit for a spelling variant where BLEU gives none |
| **chrF++_hi** | **Primary from 12/01** | Masks source-retained tokens, so untouched English scores **0 by construction** |
| BLEU | Secondary, not decisive | Comparability with prior MT work; expected to understate |
| ROUGE-L | Secondary | The baseline's reported metric [6] |
| TER, WER | Secondary | Edit-distance view |
| **CMI**, SPF, M-index [12], [2] | Code-mixing | Is the output actually mixed, and like the references? |
| Devanagari rate | **Gate** | FR-1 is binary: zero codepoints |
| Tagger coverage | Diagnostic | Bounds how much a CMI figure can be trusted |
| Krippendorff α [10] | Human study | Agreement per dimension (298B) |

**The decision rule, written before any arm ran.** `DECISION_RULE` lives in the
harness beside the numbers it judges: null floor of 1.0 chrF++ or 2× the M1 seed
standard deviation, whichever is larger; α = 0.05; paired bootstrap at 1,000
resamples with seed 12345; and a success bar of ≥3.0 gain with non-overlapping
seed error bars. `meets_success_bar` returns **`None`** at a single seed, so a
one-seed arm cannot be awarded a verdict by accident.

**Anchors as a validity test, not decoration.** Every scored run also scores
three anchors: FLOOR (the untouched English source), CEILING (a held-out human
reference) and SHUFFLE (references paired with the wrong sources). The primary
metric is accepted only if **CEILING > SHUFFLE**. This is the mechanism that
detected the metric defect in §VI-E, and it did so inside the harness's own
output before any reader noticed.

**Error-analysis plan, fixed in advance.** Metrics alone cannot say *what* a
model gets wrong, so a coding protocol was registered on 11/09 before any real
output existed: a sample drawn at random rather than hand-picked, system names
hidden from the coder, a fixed five-category taxonomy — spelling, switching,
script, adequacy, fluency — plus a *reference artifact* category for outputs
that are acceptable but differ from the single reference, and a second coder on
a 30-row overlap with Krippendorff's α [10] per category. §VI-D is that protocol
executed; the agreement half of it is not done, and §VI-D says so.

**System-level metrics.** Beyond output quality, each run records wall-clock
time, GPU-hours and peak memory, and the prototype records warm-start and
per-request latency against NFR-1's ten-second interactive bar. Those appear in
§V-B rather than §VI because they are properties of the deployed system rather
than of the model.

## E. First Model Implementation

### 1) Architecture and training procedure

M2 adapts Qwen2.5-7B-Instruct with QLoRA [5]. The backbone is quantized to 4-bit
NF4 with double quantization and frozen; LoRA adapters [8] of rank 32 and alpha
64 are trained on all seven linear projections.

!TABLE M2 Training Configuration
| Parameter | Value |
|---|---|
| Base model | Qwen2.5-7B-Instruct |
| Quantization | NF4, double, compute dtype bf16 |
| LoRA rank / alpha / dropout | 32 / 64 / 0.05 |
| Target modules | `q,k,v,o,gate,up,down` |
| Trainable parameters | **80,740,352 (1.06%)** |
| Learning rate / schedule | **2e-4**, cosine, 3% warmup |
| Effective batch / max length | 32 / 512 tokens |
| Steps per seed | **351** |
| Seeds | **13, 42, 1337** |
| Hardware | **A100-SXM4-40GB** |
| GPU-hours | **1.277** (three seeds) |

Loss is masked to the completion, so the model is never trained to reproduce the
prompt — which matters here because the prompt contains the English source, and
training on it would reward exactly the copying behaviour §VI-E identifies as the
central failure.

### 2) Hyperparameter search and learning curves

!FIG reports/figures/fig7_training_curves.png | M2 training and validation loss across seeds, including the diverged learning-rate run.

The learning-rate search is reported with its limitation stated: it was run on
the **MLX laptop path at batch size 1**, not on the A100 at the reported batch
size, because GPU hours were scarce enough that spending them on a sweep would
have cost a seed. It identified divergence above 5e-4; the reported A100 runs use
2e-4 and did not diverge. The diverged run is kept in the figure rather than
cropped out.

### 3) Compute actually consumed

Total project consumption is **15.441 GPU-hours** against a 165-hour cap: 1.508
for the entire reported A100 session (M1 and M2, all seeds), 12.402 for the
ablation and 1.531 for the tokenizer studies. The dominant cost is not training
the reported model — it is **measuring** it.

**A defect in our own accounting, reported rather than quietly fixed.** The
roll-up script books every run as `pre-contract` while the M1 and M2 arm rows
read 0.000 spent against allocations of 2 and 25 hours, so roughly 27 hours of
finished work are double-counted in the projection. The arithmetic of the cap
holds; the attribution does not, and it is logged as an open issue.

## F. Baseline Reproduction

We set out to reproduce **Gahoi et al. [6], Table 2, row 3: ROUGE-L 0.617**. We
did not, and the template is explicit that a documented failure is a legitimate
result while an undocumented one is a missing deliverable. This is the
documentation.

!TABLE Published Versus Reproduced Baseline
| Row | System (as published) | ROUGE-L | Our reproduction |
|---|---|---|---|
| 1 | Pipeline without dictionary | 0.391 | — |
| 3 | **Full system** | **0.617** | **Unreachable** |
| | Difference attributable to the dictionary | **0.133** | **Never released** |

The recipe was rebuilt from the paper, implemented and tested; it is committed
and ready for a GPU. Three obstacles stopped it, in increasing severity.

- **No hours were scheduled.** 15 GPU-hours were reserved for it and **0** were
  spent, while the ablation consumed 11.613 outside any arm allocation. This is
  a planning failure and ours.
- **The test references were never released.** The WMT22 MixMT Subtask-1 page
  lists training and validation only; the test entry still reads "TBD". Even with
  a GPU, the comparison could only have been indicative, scored on our own split.
- **The recipe cannot be matched in principle.** The paper's reduced vocabulary
  and its training split were not released, and its human-reference count
  (2,176) does not match the 1,976 rows of the public file — so the organizers'
  split was not the public one.

**Row 3 is therefore reported as unreachable rather than unattempted.** Of the
0.226 ROUGE-L separating row 1 from row 3, **0.133 is a dictionary nobody
outside the authors' team can rebuild.** A project that had adopted 0.617 as a
quality gate without reading for this would have spent its entire baseline
budget pursuing a number that cannot be reconstructed.

**What this costs us, stated plainly.** Our own evaluation plan made the
harness's credibility conditional on reproducing a published number. Since we
did not, §VI's benchmark rows are **uninterpreted measurements on the project's
own standard** rather than results calibrated against external work. The 15
reserved hours carry forward to 298B against a different, reproducible target.
