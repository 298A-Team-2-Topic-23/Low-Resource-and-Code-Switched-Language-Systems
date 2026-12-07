## A. Data Process

The path from raw corpus to analysis-ready splits is four stages, each writing
an artifact the next stage reads, and all four run as one command
(`make pipeline`). No stage mutates its input.

!FIG reports/figures/fig3_1_lineage.png | Data lineage. Raw corpus to frozen splits, with the leakage gate between grouping and splitting.

!TABLE Pipeline Stages, Tooling and Output Artifact
| Stage | Operation | Tool | Output |
|---|---|---|---|
| 1 Ingest | Read CSV, map columns, explode reference lists, hash input | `lrcs.data.ingest` | Records + provenance block |
| 2 Clean | Validate, filter, deduplicate | `lrcs.data.clean` | 4,674 records + attrition table |
| 3 Group and split | Group by source, MinHash near-duplicates, **leakage gate**, split | `lrcs.data.split` | `hinge_split_manifest.json` |
| 4 EDA | Statistics, code-mixing measures, figures | `lrcs.data.eda` | `data_statistics.json`, Figs. 4–8 |

The ordering is deliberate. Grouping precedes splitting so that **all references
for one English source land in the same split** — splitting at the record level
would place two Hinglish renderings of the same sentence on either side of the
train/test boundary, which is leakage that no later check would catch. The gate
runs between grouping and splitting and **exits 3 without writing a manifest**
if any test source appears in train.

Reproducibility is designed in at this layer: the pipeline is seeded (42), and
regenerating the manifest produces a **byte-identical** file, verified nightly
in CI.

## B. Data Collection

### 1) Sources, parameters and quantity

The primary source is HinGE [21], collected by script with its SHA-256 recorded:
`dcfaf37c…c9c3`, 1,591,630 bytes, ingested 11/10/2026. The file holds **1,976**
English–Hindi sentence pairs. Each pair carries a list of human-written Hinglish
references, which the ingest stage explodes into one record per reference,
yielding **4,799** records.

!TABLE Raw Corpus Fields as Collected
| Field | Type | Mapped to | Note |
|---|---|---|---|
| `English` | string | `english` | Source sentence |
| `Hindi` | string | `hindi` | Devanagari reference |
| `Human-generated Hinglish` | list | `hinglish` | **Exploded**: 1–5 refs per pair |
| `WAC`, `WAC rating1/2` | float | — | Word-level quality ratings, unused in 298A |
| `PAC`, `PAC rating1/2` | float | — | Phrase-level ratings, unused in 298A |

Column mapping is **inferred from the header** and recorded in the provenance
block, so a corpus with different column names fails loudly rather than
silently mapping the wrong field.

**A discrepancy we did not resolve silently.** The HinGE paper reports 4,803
human references; counting directly off the released file gives **4,799**. The
four-record gap is recorded as open rather than reconciled by assumption, and
the number used throughout this report is the one we counted.

**Is 4,674 records enough?** For adaptation rather than pre-training, yes, and
the ablation in §VI-C is the evidence: validation loss bottoms at step 225 of
351, meaning the model stops extracting new signal roughly two-thirds of the way
through a single pass-equivalent. More of the same corpus would not help; more
*register diversity* would. That is a data-collection conclusion drawn from a
training curve, and it is why 298B's M4 arm proposes synthetic augmentation
rather than simply scraping more encyclopedic text.

**Sampling plan.** No sampling is applied: the corpus is small enough to use
whole, which removes a class of selection bias at zero cost. The only reduction
is the 2.6% removed by the cleaning filters below, each of which is recorded
with a reason and examples.

### 2) Sample of raw records

!TABLE Sample Record From the Raw Corpus
| Field | Value |
|---|---|
| `English` | It was presented to the Legislative Council in 1856 and was passed in 1860. |
| `Hindi` | इसे 1856 में विधायी परिषद के समक्ष प्रस्तुत किया गया और 1860 में पारित किया गया। |
| `Human-generated Hinglish` | `['Ise 1856 mein legislative council ke saamne rakha gaya aur 1860 mein paas kiya gaya.', …]` |

Two properties of this sample drive every later design decision. The Hinglish
reference keeps *legislative council* in English while inflecting Hindi function
words in Roman script — so a metric needs partial credit for romanized forms.
And the register is **encyclopedic, not conversational**: HinGE derives from
Wikipedia-style text, whereas deployed Hinglish is chat. We report this as a
coverage gap in §III-F rather than treating the corpus as representative.

## C. Data Pre-processing

### 1) Cleaning and validation rules

Five filters run in a fixed order, each recording how many records it removed
and three example identifiers so any decision can be re-examined.

!TABLE Cleaning Filters, Parameters and Attrition
| Filter | Rule | In | Removed | % |
|---|---|---|---|---|
| `missing_field` | Any of english/hinglish empty | 4,799 | 0 | 0.00 |
| `not_romanized` | Devanagari share > **0.2** in the Hinglish field | 4,799 | **25** | 0.52 |
| `untranslated` | Hinglish identical to English | 4,774 | 0 | 0.00 |
| `length_bounds` | Outside **2–60** words | 4,774 | **87** | 1.82 |
| `length_ratio` | Length ratio > **3.0** | 4,687 | **11** | 0.23 |
| `exact_duplicate` | Identical (source, reference) | 4,676 | **2** | 0.04 |
| | **Retained** | | **4,674** | **97.4%** |

Attrition is **2.6%**, which is low enough to state plainly that cleaning did
not reshape the corpus. The largest filter, `length_bounds`, removes fragments
and runaway sentences that would dominate a character-level metric.

The `not_romanized` filter is the one with a judgement in it. A Hinglish
reference containing more than 20% Devanagari is not romanized Hinglish and
would teach the model to emit the script FR-1 forbids. Twenty-five records
crossed that line.

### 2) Before and after

!TABLE Representative Records Before and After Pre-processing
| Case | Before | After |
|---|---|---|
| Accepted | `Ise 1856 mein legislative council ke saamne rakha gaya…` | Unchanged; NFC-normalized; `devanagari_share` 0.0 |
| `not_romanized` | `यह 1856 में council ke saamne rakha gaya` | **Removed** — Devanagari share 0.46 > 0.2 |
| `length_bounds` | `Haan.` (one word) | **Removed** — below the two-word floor |
| `length_ratio` | 8-word English → 31-word Hinglish | **Removed** — ratio 3.9 > 3.0 |
| `exact_duplicate` | Second identical (source, reference) pair | **Removed** — first instance retained |

The `after` column is the point of recording attrition with examples: a reader
can check that each filter removed what it claims to remove, rather than
trusting a count.

### 2) Sample after pre-processing

!TABLE The Same Record After Cleaning
| Field | Value |
|---|---|
| `id` | `a3f1…` (stable hash of source + reference) |
| `english` | It was presented to the Legislative Council in 1856 and was passed in 1860. |
| `hinglish` | Ise 1856 mein legislative council ke saamne rakha gaya aur 1860 mein paas kiya gaya. |
| `source_id` | Group key shared by all references of this English sentence |
| `devanagari_share` | 0.0 |
| `n_words_en / n_words_hi` | 14 / 15 |

Cleaning flattens the reference list into independent records while preserving
`source_id`, which is what makes source-disjoint splitting possible two stages
later.

## D. Data Transformation

### 1) Transformations applied

!TABLE Transformations: Input, Operation, Output and Rationale
| Input | Operation | Output | Rationale |
|---|---|---|---|
| Reference list | Explode to one record per reference | 4,799 records | Each human rendering is a valid target |
| Raw text | NFC Unicode normalization | Normalized text | Same grapheme, one encoding |
| Text | LinCE-style word-level tagging [1], [4] | `lang1`/`lang2`/`ambiguous`/`other` | Enables CMI, SPF, M-index |
| Tagged tokens | CMI, switch-point fraction, M-index, burstiness [12], [7] | Per-record measures | Quantifies code-mixing |
| Source text | MinHash + LSH, 4-shingles, 96 permutations | Near-duplicate groups | Prevents paraphrase leakage |
| Cleaned records | Chat-format serialization | `*.jsonl` | Matches the backbone's template |

The tagger is lexicon-driven: a token is `lang2` only if it appears in a
323-marker spelling lexicon, and `lang1` only if it appears in the English
source. Anything else is `other` and **does not enter CMI at all**. This is a
real limitation, and we report tagger coverage beside every CMI rather than
quoting the index alone — §V-C shows an input where coverage collapses to 0.04
and the measure becomes meaningless.

### 2) Sample after transformation

The supervision format is the backbone's chat template, with the system prompt
stored in `data/sft/hinge/manifest.json` so that training and serving cannot
drift apart:

!TABLE Transformed Training Record (Chat Format)
| Role | Content |
|---|---|
| `system` | You translate English into Hinglish: conversational Hindi-English code-mixed text written in the Roman alphabet. Keep common English words in English. Never use Devanagari script. Reply with the translation only. |
| `user` | Translate to Hinglish:\nThey also wanted to be treated as equals in a democratic society. |
| `assistant` | Unhone yah iccha bhi vyakt ki they should be treated as equals in a democratic society. |

Note the target: the human reference itself code-switches mid-sentence, keeping
the English clause intact. This is what the model is asked to learn, and it is
also why a metric that rewards English retention is dangerous here (§VI-E).

## E. Data Preparation

### 1) Split strategy and leakage prevention

Splits are **source-disjoint**, not record-disjoint, at a nominal 80/10/10 over
*groups*. Grouping merges exact and near-duplicate English sources, so
paraphrases of one sentence cannot straddle the boundary. A cap of **5%** of any
split from a single group prevents one heavily-referenced sentence dominating.

!TABLE Prepared Dataset Splits
| Split | Records | Unique sources | Groups | File |
|---|---|---|---|---|
| Train | **3,738** | 1,549 | 1,549 | `train.jsonl` |
| Dev | **468** | 192 | 192 | `valid.jsonl` |
| Test | **468** | 197 | 196 | `test.jsonl` |
| **Total** | **4,674** | **1,938** | **1,937** | |

Near-duplicate detection found **1** pair across 1,938 sources, merging two into
one group. That the number is small is itself the finding: HinGE's sources are
genuinely distinct, so the risk this stage guards against did not materialize —
but the guard runs anyway, because the cost of checking is a second and the cost
of not checking is an invalid benchmark.

**Leakage result.** The gate reports **zero** test sources appearing in train.
It exits 3 and writes no manifest if that is ever false; it has never had to.

**Freezing.** The manifest was frozen at Team Meeting 1 (10/08) and has not
changed since. Re-deriving it with seed 42 yields a byte-identical file, which
nightly CI re-verifies against committed hashes.

### 2) Sample of prepared data

Evaluation needs all references for a source, so the test split is also written
in a grouped form, averaging **2.376 references per source** across 197 sources:

!TABLE Prepared Evaluation Record (Multi-Reference)
| Field | Value |
|---|---|
| `english` | All his reviews are based on this criterion and hence do not go further than assessing the thought and discussing the language. |
| `references`, 1 of 2 | All his reviews are based on this criterion, Atah vah vichaaro ke mulyankan aur bhasha ki charcha se aage nahi badh paate. |
| `references`, 2 of 2 | Unki samikshaye inhi maapdando par aadharit hoti he and hence do not go further than assessing the thought and discussing the language. |

These two references switch at **opposite points** in the same sentence — one
keeps the first clause in English, the other the second. A single-reference
evaluation would score a model as wrong for matching the other valid rendering,
which is why §VI reports the multi-reference figure and why §III-F quantifies
how often a source has only one.

## F. Data Statistics

### 1) Summary across all stages

!TABLE Record Counts at Every Pipeline Stage
| Stage | Unit | Count |
|---|---|---|
| Raw file | Sentence pairs | 1,976 |
| Ingested | Records (refs exploded) | 4,799 |
| Cleaned | Records retained | 4,674 (97.4%) |
| Grouped | Source groups | 1,937 |
| Prepared | Train / Dev / Test | 3,738 / 468 / 468 |

### 2) Tokenizer burden

The orthographic-variance hypothesis predicts that romanized Hindi is
tokenized inefficiently. Measured on the backbone's tokenizer:

!TABLE Tokenizer Fertility by Language Slice
| Slice | Lines | Fertility | Severe-split rate | Vocab coverage |
|---|---|---|---|---|
| English | 1,976 | **1.247** | 0.013 | 0.541 |
| Hinglish | 4,799 | **1.636** | 0.046 | 0.310 |
| Romanized Hindi | 30 | **1.909** | 0.012 | 0.219 |
| Devanagari Hindi | 1,976 | **4.636** | **0.554** | **0.012** |

Devanagari costs **3.7×** more tokens per word than English, with over half its
words severely split and almost no vocabulary coverage — strong support for
romanizing rather than working in Devanagari [9]. Hinglish sits between, at
1.31× English.

The variant-specific measure is sharper: the mean **spelling-variant burden is
1.832 tokens per surface form**, and only **27.3%** of variants survive as a
single token. That is the quantity M3's vocabulary extension is designed to
reduce, and the number against which it will be judged.

!FIG reports/figures/fig4_spelling_variants.png | Spelling-variant burden. Tokens spent per surface form across known spellings of one word.

### 3) Code-mixing distribution

!FIG reports/figures/fig2_cmi_distribution.png | Code-Mixing Index across the corpus. Mean 25.34.

!FIG reports/figures/fig3_switch_point_fraction.png | Switch-point fraction. Mean 0.240.

The corpus sits at mean **CMI 25.34** and **SPF 0.240** — genuinely mixed rather
than mostly-English text with occasional borrowings. These are the reference
values §VI compares model output against, and M2 lands within 0.004 M-index and
0.008 SPF of them.

!FIG reports/figures/fig1_sentence_lengths.png | Sentence-length distributions for English and Hinglish after cleaning.

!TABLE Code-Mixing Measures by Split
| Split | Records | Mean CMI | Mean SPF | Sources |
|---|---|---|---|---|
| Train | 3,738 | 25.3 | 0.240 | 1,549 |
| Dev | 468 | 25.4 | 0.241 | 192 |
| Test | 468 | 25.3 | 0.239 | 197 |

The three splits agree to within 0.1 CMI and 0.002 SPF, which is the check that
matters after a grouped split: a source-disjoint partition could easily have
produced splits with different mixing characteristics, and a train/test gap
would then measure distribution shift rather than model quality.

!FIG reports/figures/fig6_variant_correlations.png | Correlations among spelling-variant measures, tokenizer burden and sentence length.

Two further measures are recorded for completeness. The **M-index** summarizes
how evenly the two languages are represented, and **burstiness** [7] captures
whether switches cluster or spread evenly — the difference between a sentence
that switches once and one that alternates throughout. Both are written per
record into the statistics artifact, and M2's proximity to the human references
on M-index (within 0.004) is the strongest positive result in §VI.

### 4) Reference imbalance and coverage gaps

!FIG reports/figures/fig5_references_per_source.png | References per source. The single-reference tail systematically understates model quality.

Sources carry between one and five references, averaging 2.376 on test. Sources
with a single reference are scored against one of several valid renderings, so
any model is penalized for producing a different legitimate answer. §VI-D
quantifies how often this *reference artifact* accounts for an apparent failure.

**Coverage gap, stated as the rubric requires.** The corpus records **no
annotator region and no first language**. Hindi–English code-mixing varies
substantially across regions, so a system trained on this data may encode one
regional register and we cannot measure which. If deployed, it would most likely
disadvantage speakers whose variety is underrepresented among HinGE's unnamed
annotators. We cannot close this gap from the data we hold; collecting those
attributes is a stated requirement for the 298B gold set, and it is the one
coverage problem fully within the team's control.

A second gap is register: HinGE is encyclopedic, while the deployment target is
conversational. §V-C demonstrates the consequence directly — a slangy
conversational input is returned **verbatim** by both models.
