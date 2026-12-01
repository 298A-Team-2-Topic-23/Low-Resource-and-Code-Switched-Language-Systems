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
- **Done the same day, after this record was committed:** the HinGE validity
  verdict and the re-scoring of every hypothesis file in the repository. The
  outcome is in the section below, which was written after the numbers.

## Departure, recorded

The 2026-11-11 registration said the metric would not change. It has, once,
for the reason above, after the result that forced it was committed with its
provenance, and before any system was scored on the replacement. The old
numbers are not deleted; they are reported beside the new ones with their
floor. If chrF++_hi is rejected by its own validity rule on HinGE, that is
reported too, and the project goes back to ranking on code-mixing distance to
the human references until a metric that passes is registered.

## Outcome on HinGE — written after the numbers, 2026-12-01

`data/sft/hinge/test_references.jsonl` rebuilt from the pinned HinGE release
(sha256-verified) at seed 42: the same 197 sources, in the same order, as the
tokenizer study; 194 of them multi-reference. Every raw chrF++ figure the study
reported reproduces to three decimals, so the two runs are on one denominator.

**Validity: ACCEPTED.** CEILING 24.31 vs SHUFFLE 9.42 on chrF++_hi. A human
translating the right sentence beats a human translating the wrong one by 15
points; the metric separates content from Hindi-ness. Coverage 197 of 197.

| system | chrF++_hi | 95% CI | raw chrF++ | produced tokens / output | share of tokens retained from the source |
|---|---:|---|---:|---:|---:|
| **a human translator (CEILING, n=194)** | **24.31** | | 33.90 | 7.1 | 0.49 |
| Llama-3.1-8B zero-shot | 22.21 | [20.94, 23.54] | 33.68 | 12.1 | 0.23 |
| Qwen2.5-7B zero-shot (study) | 13.32 | [11.87, 14.71] | 46.70 | 8.0 | 0.48 |
| M1 zero-shot Qwen2.5-7B-4bit (MLX, 2026-11-10) | 12.91 | [11.22, 14.64] | 43.27 | 8.4 | 0.45 |
| Gemma-2-9B zero-shot | 9.83 | [7.83, 11.84] | 53.87 | 3.1 | 0.71 |
| **a human translation of the wrong sentence (SHUFFLE)** | **9.42** | | 11.00 | | |
| M2 LoRA it500 seed42 — run A of `reports/m1_m2_comparison.md` | 8.15 | [6.63, 9.80] | 57.81 | 2.9 | 0.76 |
| BLOOMZ-7b1 zero-shot | 6.76 | [5.97, 7.48] | 34.12 | 8.6 | 0.43 |
| English source, untouched (FLOOR) | 0.00 | | 62.15 | 0.0 | 1.00 |

Three things the table says that the raw column could not.

1. **The ranking inverts.** Raw chrF++ put Gemma first and Llama last; on
   what was actually produced, Llama is within two points of a human and
   Gemma is at the shuffle. Gemma produces 3.1 Hindi tokens per sentence and
   retains 71% of the English; Llama produces 12.1 and retains 23%.
2. **The one M2 generation file in the repository is below the shuffle.**
   `results/m2.s42.test.txt` is run A of the comparison report — the MLX it500
   short run, raw 57.81 — not the three-epoch recipe (raw 51.68 over three
   seeds). It retains 76% of the English, produces 2.9 tokens per sentence
   against the human 7.1, and only 4% of its tokens are Hindi content words
   (`unk`) against the human 25%: it decorates copied English with `koi ke hai
   ki`. Raw chrF++ paid 57.81 for that. The three-epoch recipe's generations
   were not kept, so **the project's reported model has never been scored on
   the metric it is now judged by**. The ablation's reference arm will be the
   first measurement, and its epochs curve (P1) the first controlled test of
   whether the raw drop from run A to run B was the retention artefact.
3. **The direction of H2 reverses, post hoc.** Across the four study
   backbones, Spearman ρ(spelling-variant burden, chrF++_hi) = **+0.8** where
   the registered test on raw chrF++ gave −0.8; and ρ(per-byte NLL, chrF++_hi)
   = **−1.0** where raw gave +0.4. On produced material, the backbone that
   models Hinglish text best (lowest per-byte NLL) translates into it best,
   and tokenizer burden does not predict quality in the direction H2 claimed.
   This is n = 4, computed after the metric was chosen, and is reported as an
   exploratory re-analysis, not a verdict. The registered H2 verdict on raw
   chrF++ stands as computed. If the next study pre-registers the test on
   chrF++_hi, the hypothesis to write down is that **pretraining exposure,
   not tokenization, is the first-order cause** of zero-shot quality here —
   which is the question the professor asked.

Every row is in `results/results.jsonl` with its anchors, bootstrap and the
hypothesis file it was scored from; `python evaluation/run_eval.py --report
results/results.jsonl` prints the table with the verdict line.
