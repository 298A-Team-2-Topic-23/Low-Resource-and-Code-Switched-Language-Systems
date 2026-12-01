# Primary metric re-registration — 2026-12-01

**Decision.** The primary metric for English → Romanized Hinglish generation is
**chrF++_hi**: chrF++ computed over what the system had to *produce*, after every
token retained from the English source is removed from hypothesis and references
alike. It replaces raw chrF++, registered 2026-11-11 (298-79, §4.4.6), as the
metric the decision rule in `evaluation/run_eval.py` is applied to. The decision
rule itself — `max(1.0, 2 × control seed std)`, α 0.05, 1000-sample paired
bootstrap — is unchanged.

Registered before any system was scored on the new metric. The code landed in the
same commit as this record, and the test suite pins the definition below.

## Why

The tokenizer root-cause study of 2026-12-01
(`results/tokenizer_study_20261201T102501Z/`, 197 HinGE test sources,
multi-reference, T4, commit `dea541c`) produced this table on raw chrF++:

| system | chrF++ | exact copies / 197 | CMI | copy rate |
|---|---:|---:|---:|---:|
| **English source, untouched (FLOOR)** | **62.15** | 197 | 0.0 | 1.00 |
| Gemma-2-9B zero-shot | 53.87 | 49 | 13.6 | 0.25 |
| **M2 QLoRA, committed, 3-seed mean** | **51.68** | — | 24.8 | — |
| Qwen2.5-7B zero-shot | 46.70 | 29 | 19.2 | 0.15 |
| BLOOMZ-7b1 zero-shot | 34.11 | 79 | 6.4 | 0.40 |
| **a human translator (CEILING)** | **33.90** | — | 26.0 | — |
| Llama-3.1-8B zero-shot | 33.68 | 3 | 25.5 | 0.02 |

Doing nothing beats every system, including the one the project had reported as
its result, and beats a human by 28 points. The backbone that code-mixes most like
a human (Llama, CMI 25.5 against the human 26.0) scores lowest; the one that
returns the English unchanged a quarter of the time scores highest. HinGE's
references keep long English spans, so character-n-gram overlap rewards leaving
the English alone. On this corpus chrF++ ranked English retention.

The project's own harness had already reached the same conclusion from the
anchors (`evaluation/run_eval.py`, 693a9b6: "chrF++ ranks English retention, not
translation quality") and told the reader to rank on the code-mixing metrics
instead. A metric that has to be read only against anchors, with the ranking
taken from somewhere else, is not a primary metric. This record replaces it.

## Definition

For each test source *s* with hypothesis *h* and reference set *R*:

1. Tag every token of *h* and of each *r ∈ R* with `lrcs.data.clean.tag_tokens`
   against *s* — the same rule-based tagger that already scores CMI, so the mask
   is auditable with code the project had before this metric existed.
2. Drop tokens tagged `lang1` (appears in *s*, or an English function word),
   `ambiguous` (a Hindi marker that also appears in *s*), or `other`
   (punctuation, digits). Keep `lang2`, `ne`, `unk`: Hindi words, named
   entities, and anything outside the tagger's lists.
3. Join what remains, in order. A reference with nothing left is dropped from
   its set. A source with no reference left contributes nothing (a zero
   statistics vector), and the count of such sources is reported as coverage.
4. Score with sacreBLEU chrF++ (character order 6, word order 2, β 2),
   multi-reference, corpus-level from summed per-sentence statistics so the
   bootstrap and the paired bootstrap work unchanged.

The mask is decided on surface forms. **chrF++_hi (normalised)** applies the
existing spelling normalisation to the remainder afterwards, so the two variants
keep exactly the same tokens and differ only in spelling; their gap is the
spelling gap on produced material only.

**Floor.** The English source submitted unchanged is all `lang1`/`other`, so it
scores **0 by construction**. That is a property, not a finding.

## Validity rule — when this metric is rejected

A metric that replaces another has to say what would show it is also wrong.
`anchors()` computes, on the multi-reference subset:

- **CEILING** — reference #1 scored against the other references for the same
  source. A human translating the right sentence.
- **SHUFFLE** — reference #1 scored against the held-out references of the
  *next* source in the subset (a fixed rotation, so it reproduces without a
  seed). A human translating the wrong sentence. Each side is masked against
  its own English.

**Accepted if CEILING > SHUFFLE on chrF++_hi. Rejected otherwise**, and the
report says so in place of a ranking. If a human translating the right sentence
cannot beat a human translating a different one, the metric is measuring
Hindi-ness, not content. The outcome of this rule on HinGE is **not known at
registration** and will be reported whichever way it falls.

## What changes, what does not

- `evaluation/run_eval.py` computes chrF++_hi and chrF++_hi (normalised) on
  every `--ref-jsonl` run, leads every table with them, and prints the three
  anchors and the validity verdict. `--ref` runs, which carry no sources, report
  no primary rather than an approximation. `--compare` / `--ladder` now take
  `--ref-jsonl`, which the 11 Nov merge note had deferred.
- Raw chrF++, its normalised variant, BLEU, ROUGE-L, WER and TER are still
  computed and reported beside the primary, so every number in Workbook 2 can
  be read against its successor.
- The M2 ablation (`notebooks/m2_ablation_study.ipynb`) promotes and judges on
  chrF++_hi. No control seed spread exists on the new metric yet, so the
  **promotion threshold is the rule's own floor, 1.0**, and the **verdict
  threshold is re-derived from the reference arm's three seeds** before any
  verdict is computed. P1 is re-stated for the new metric (see the notebook's
  §4). Both are written to disk before any arm trains.
- **Not changed:** the tokenizer study's H1 and H2 verdicts stand as computed
  on chrF++, and are not re-judged. H2 will be re-analysed on chrF++_hi as an
  explicitly post-hoc, exploratory re-analysis, labelled as such.
- **Not yet done:** re-scoring `results/m1.test.txt` and
  `results/m2.s42.test.txt` under chrF++_hi, and the first HinGE validity
  verdict. Both need `data/sft/hinge/test_references.jsonl`, which is built by
  `scripts/fetch_data.py --only hinge` then the pipeline, and is not in this
  checkout. They are CPU work.

## Departure, recorded

The 2026-11-11 registration said the metric would not change. It has, once,
for the reason above, after the result that forced it was committed with its
provenance, and before any system was scored on the replacement. The old
numbers are not deleted; they are reported beside the new ones with their
floor. If chrF++_hi is rejected by its own validity rule on HinGE, that is
reported too, and the project goes back to ranking on code-mixing distance to
the human references until a metric that passes is registered.
