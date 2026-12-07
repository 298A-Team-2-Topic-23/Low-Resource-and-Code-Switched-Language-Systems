# 4.6 Baseline Reproduction

Linear **298-91** (parent **298-52**). **Author:** Waghmare, Sarvesh — drafted 6 December from
committed artifacts. **Owner:** Thomas Lnu, Shibin Biji, who wrote the reproduction plan this
section reports against. **This section needs his review before submission**; the judgement in
§4.6.5 in particular is his to confirm.

**This is a documented non-reproduction.** The mBART baseline of Gahoi et al. (2022) was
specified, implemented, tested and left un-run, because no GPU hours were ever scheduled for it.
The template anticipates this case directly — *"a documented failure to reproduce is a legitimate
result; an undocumented one is a missing deliverable"* — so this section reports what the paper
claims, what was built to reproduce it, what stopped the run, and what the project therefore
cannot say.

Two Linear issues (**298-15**, **298-16**) were marked Done against this work. They were reset,
because nothing was trained. That correction is part of the finding and is recorded in §7.

## 4.6.1 The published target

Gahoi et al. (2022), *Gui at MixMT 2022: English-Hinglish — An MT approach for translation of
code mixed data*, WMT 2022, 1126–1130 (ACL Anthology `2022.wmt-1.112`; eight authors, listed in
full in Appendix B). Table 2, "ROUGE-L and WER scores after different post processing tasks", on
a 500-sentence test set:

| Row | Post-processing | ROUGE-L | WER | Reproduced here |
|---|---|---:|---:|---|
| 1 | Normal output | 0.39091 | 0.81884 | **not run** |
| 2 | With automated transliteration | 0.48376 | 0.72561 | **not run** |
| 3 | + dictionary-based transliteration | **0.61667** | **0.63342** | **unreachable — see below** |

The project's original gate was row 3, 0.617 / 0.633. Reading the paper closely moved it, and
that decision predates this week:

**The model's own output is row 1, at 0.391.** All **0.226** ROUGE-L between row 1 and row 3 is
post-processing applied *after* the model, and **0.133** of it is the dictionary step alone. That
dictionary — *"a dictionary of most common words and numbers with their corresponding
transliterated Roman text"* — was never released. **Row 3 cannot be rebuilt by anyone outside
the authors' team**, so it was never a reproducible target. The gate was re-pointed at rows 1
and 2, with a tolerance of 0.01 ROUGE-L against row 2 on the MixMT test set, fixed before any
number existed. `run_eval.py --check-baseline` still prints its verdict against 0.617, and a
miss there is the expected result rather than a harness failure.

That is itself worth stating as a finding about the literature: **more than half the headline
improvement in the published row is a post-processing step that cannot be reproduced**, and a
project that had adopted 0.617 as its quality gate without reading for that would have spent its
baseline budget chasing an unreachable number.

## 4.6.2 What was built

The reproduction is not a plan; it is committed, tested code that has never had a GPU.

| Artifact | What it is |
|---|---|
| `docs/baseline/gahoi_reproduction.md` | The recipe rebuilt from the paper, **written before the reproduction ran** — what the paper specifies, what it omits, and what was assumed in its place |
| `models/train_mbart_baseline.py` | The trainer, `facebook/mbart-large-cc25`, with the paper's settings in a `PAPER` constant and the assumptions in an `ASSUMED` constant, each written into every run record |
| `models/transliterate.py` | The post-processing step for row 2, `indicate` backend |
| `notebooks/baseline_gahoi_colab.ipynb` | Both conditions end to end on a Colab GPU: manifest verification, training, transliteration, scoring, results table. `PROFILE = "smoke"` proves the path before `"full"` |
| `tests/test_mbart_baseline.py` | CPU-side coverage: argument handling, input assembly, label smoothing, the condition switch |

Nine settings the paper specifies are followed exactly, including label-smoothed cross-entropy,
Adam at β₁ 0.9 / β₂ 0.98 / ε 10⁻⁶, polynomial decay, lr 3 × 10⁻⁵, dropout 0.3, and 10,000 steps
with 2,500 warm-up. Six it does not specify are assumed and **named as assumptions** — how the
English and Hindi inputs are joined (`english </s> hindi`), the target language code (`hi_IN`),
the label-smoothing value (0.1), beam size (5), the reading of "batch size of 512 tokens" as 8
sentences, and the ROUGE-L/WER tooling, which the paper describes in prose without naming a tool
or a tokenisation.

## 4.6.3 Why it did not run — three obstacles, each evidenced

**1. No GPU hours were ever scheduled for it.** This is the binding reason.
`docs/baseline/gahoi_reproduction.md` §5 says so in its own words: *"Not run yet: no GPU was
available to this work."* The 298-72 budget reserves **15 GPU-hours** for the baseline and not
one was spent. Every hour the project did spend — **15.441 of 165** — went to M1, M2, the
tokenizer study and the seven-arm ablation. The 11.613 hours the ablation consumed were
themselves outside any arm allocation (§6.5.5), so in practice the baseline's reservation was
spent on work that was never budgeted.

**2. The MixMT Subtask-1 test set was never released.** The paper's Table 2 is on a 500-sentence
test set that *"also had both English sentence and its corresponding Hindi sentence"*. The WMT22
task page lists training and validation links only; its test-phase entry still reads "TBD", and
CMU Hinglish DoG replaced the evaluation surface. So even with the GPU, the reproduction could
only have been scored on the **HinGE test split** — 468 records over 197 sources — which makes
any comparison with Table 2 **indicative, not like-for-like**. That is written into the plan:
every result row is required to name the test set it used.

**3. The recipe cannot be matched exactly even in principle.** Two further non-reproducibles,
both recorded before the run:

- **Vocabulary.** The paper reduced mBART's vocabulary to tokens in the task data, the IIT
  Bombay corpus and Dakshina. That vocabulary was not released, so the full vocabulary would be
  used — a larger model on the same pretrained weights.
- **Training data.** The paper trained on HinGE's synthetic *and* human parts (3,263 + 1,800
  train, 396 + 376 validation). The project's frozen splits hold human references only, 3,738
  train over 1,549 sources. The paper's human count, 2,176 sentences, also does not match the
  1,976 rows of the public release the project holds, so **the organisers' split was not the
  public file** — another thing an outside reproduction cannot recover.

## 4.6.4 What the project loses by this

Stated plainly, because the whole purpose of the baseline was to license the model results.

Workbook 2 §4.4 made the harness's credibility conditional on this: *until the evaluation harness
reproduces a published number, no model result can be interpreted.* That condition **has not been
met**, so §6.2's M1 and M2 numbers are, on the project's own standard, **uninterpreted
measurements rather than validated results** — which is what Progress Report 2 Part D committed
to reporting in this case.

Two things partly mitigate it, and neither is a substitute:

- **The harness is independently validated on anchors.** §6.1's FLOOR / CEILING / SHUFFLE
  anchors, and the metric-validity rule they implement, caught a defect no baseline reproduction
  would have caught: that the project's own primary metric was ranking English retention (§6.5.1).
  A reproduced external number would not have revealed that; the anchors did.
- **There is no reproduced baseline to compare M1 and M2 against.** §6.2 says so in its table
  rather than leaving the row blank, and the M1-to-M2 contrast is internal and therefore still
  meaningful on its own terms.

## 4.6.5 Where it goes

**298B, first in the build order, before any new model arm.** §8.3 places it there deliberately:
15 GPU-hours, on CMU Hinglish DoG now that the MixMT test set is gone, scored at three seeds
(13, 42, 1337) like every other reported number. The reason it leads is that it is the harness
credibility gate — running M3 and M4 before it would add results the project still could not
interpret.

Issues **298-15** and **298-16** are reset and moved there with that estimate; **298-52** stays
open as the parent.

*Done when:* the table in §4.6.1 has numbers in its reproduced column, scored on a named test
set, with run records cited — and if it still misses rows 1 and 2, that is reported as a finding
about the recipe or the harness, with the evidence.
