# 6.4 Failure Study

Linear **298-84**. Written by Savalia, Jenil Sanjaybhai.

[PENDING: the codes behind section 6.4 are a first pass, not yet reviewed row by row by coder 1, and coder 2 has not coded the 30 overlap rows. After both, re-run `python scripts/error_analysis_sheet.py summarise --dir analysis/error_analysis/run1`, update the counts below, and delete this line. Owner Savalia, Linear 298-84.]

This section reads 100 outputs one at a time and says what is wrong with each. Section 6.5 reports
where the system loses in aggregate; this section reports why, on a sample whose size, seed and
categories were fixed before any real output existed.

The short version: **90 of the 100 outputs would not be accepted as a reference translation.**
The zero-shot model fails mostly by handing the English back. The fine-tuned model stops doing
that and fails instead by writing Hindi that is wrong.

## 6.4.1 The sample and how it was coded

Everything here follows `analysis/error_analysis/CODEBOOK.md`, committed on 9 November 2026
(`a5162cb`), when the repository held only smoke runs on synthetic data.

| Decision | Value |
|---|---|
| Surface | HinGE test split, frozen (`6ac5d302…`): 197 unique English sources, 468 references |
| Sample | 50 unique sources, drawn uniformly at random with seed 84 |
| Systems | M1 zero-shot and M2 QLoRA, on the same 50 sources: 100 outputs |
| M1 file | `results/m1.test.txt`, the Qwen2.5-7B zero-shot run of 10 November |
| M2 file | `results/ablation_20261202T101212Z/hyps/abl.reference.s13.txt`: the M2 recipe at the registered training seed 13 |
| Shown to the coder | English source, all references, the output. No system name, no score |
| Judgement | One or more of eight failure codes, or `OK`; and acceptable, yes or no |

**One amendment, dated in the codebook.** The codebook registered M2, M3 and M4. M3 and M4 were
never trained, so on 6 December the comparison became M1 against M2 (`7bdfb4b`, committed before
the coding sheets were generated in `c46e181`). The sample, the seed, the codes and the blinding
did not change. The registered question, whether M3's gain is concentrated in spelling errors,
cannot be answered this semester and is not answered here. It moves to 298B with its decision
table intact.

**Why this M2 file.** Section 6.5.4 records that the generations of the 11 November A100 run were
lost. The ablation's `reference` arm is the same recipe re-run on an L4 with its outputs kept,
and its seed-13 file is the only seed-13 M2 output that exists. `results/m2.s42.test.txt` was not
used: it is seed 42, and it is the 500-iteration run that section 6.5 calls undertrained.

**A failure case** is an output marked not acceptable: it would not be accepted as a gold
reference under annotation guidelines v1 (`data/goldtestset/annotation_guidelines.md`). That bar
is deliberately the project's own, and it is strict. Section 6.4.4 shows that some of HinGE's
human references would not clear it either.

The sheet, the sealed key, every code and a one-line note per output are in
`analysis/error_analysis/run1/`. `summary.json` there holds every count in this section.

## 6.4.2 The taxonomy and its distribution

The eight failure codes, as registered. An output can carry several.

| Code | Assigned when |
|---|---|
| `SWITCH_HIGH` | Too much English: the English sentence with token Hindi, or a copy of the source |
| `SWITCH_LOW` | Too little English: formal Hindi where a bilingual writer keeps the English word |
| `SWITCH_BOUNDARY` | A switch inside a phrase whose word order differs between the two languages |
| `ADEQUACY` | Meaning is omitted, added or wrong |
| `FLUENCY` | Ungrammatical or unnatural Hinglish that no other code explains |
| `SPELLING_ERROR` | A recognisable word in a form no Hinglish writer would use |
| `SPELLING_VARIANT` | A correct word in an attested non-canonical form, such as `samaj` for *samajh* |
| `SCRIPT` | Any Devanagari character |

**Failure cases: 90 of 100.** M1 fails on 48 of its 50 outputs and M2 on 42 of 50. Counted by
source: both systems fail on 41 of the 50, only M1 on 7, only M2 on 1, and neither on 1. No
source received the same output from both systems.

Distribution of codes over the 90 failure cases:

| Code | M1 (48 failures) | M2 (42 failures) | Both (90) |
|---|---:|---:|---:|
| `FLUENCY` | 28 | 24 | 52 |
| `ADEQUACY` | 17 | 28 | 45 |
| `SWITCH_HIGH` | 24 | 5 | 29 |
| `SWITCH_BOUNDARY` | 3 | 7 | 10 |
| `SWITCH_LOW` | 0 | 8 | 8 |
| `SPELLING_ERROR` | 3 | 1 | 4 |
| `SCRIPT` | 3 | 0 | 3 |
| `SPELLING_VARIANT` | 1 | 1 | 2 |

The columns sum to more than the number of failures because codes co-occur. The largest overlap
is `ADEQUACY` with `FLUENCY`, on 32 outputs: Hindi that is both ungrammatical and wrong. Every
one of M1's 17 adequacy failures is also a fluency failure. Only 15 of M2's 28 are; the other 13
are grammatical Hindi that says the wrong thing.

The registered analysis groups the codes into five categories and compares the systems on the
same 50 sources. The difference is M1's rate minus M2's, with a 95% interval from 1,000 bootstrap
resamples of the sources at seed 84:

| Category | M1 | M2 | M1 − M2 | 95% interval |
|---|---:|---:|---:|---|
| Switching (any of the three) | 52% | 28% | **+24 points** | [+4, +44] |
| Adequacy | 34% | 56% | **−22 points** | [−38, −4] |
| Fluency | 56% | 52% | +4 points | [−14, +24] |
| Script | 6% | 0% | +6 points | [0, +14] |
| Spelling (either code) | 8% | 4% | +4 points | [−6, +14] |
| Acceptable | 4% | 16% | | |

Two intervals exclude zero, and they point in opposite directions. Fine-tuning removed 24 points
of switching failures and added 22 points of adequacy failures. The codebook warned that
differences much below 15 to 20 points are unlikely to be distinguishable at 50 sources, so the
fluency, script and spelling rows are reported as inconclusive, not as no effect.

## 6.4.3 Example cases

Quoted exactly as generated. Row numbers are those of `coding_sheet.csv`.

| Row | System | English source | Output | Codes |
|---|---|---|---|---|
| E016 | M1 | Ready to create file systems and mount partitions? | Ready to create file systems and mount partitions? | `SWITCH_HIGH` |
| E005 | M1 | Any one document which provides customer information to the satisfaction of the bank will suffice | Any one document which provides customer information to the satisfaction of the bank will suffice milenge. | `SWITCH_HIGH`, `FLUENCY` |
| E029 | M1 | An error occurred while trying to set up sync. | An error occurred while trying to set up sync. में एक त्रुटि हो गई थी जब सिंक की सेटअप करने की प्रयास कर रहे थे। | `SCRIPT`, `SWITCH_HIGH` |
| E093 | M1 | I can't find my provider and I wish to enter it manually: | Main provider nahi mil raha hai aur main ithe manually enter karna chahti hoon: | `FLUENCY`, `SPELLING_ERROR` |
| E019 | M2 | OPV can be given to children till 5 years of age. | OPV can be given to children isskatt tak 5 varsho ke liye. | `ADEQUACY`, `FLUENCY` |
| E075 | M2 | The Englishman ' s eyes lit up . | Angrezi wale ka pichha chhod diya. | `ADEQUACY` |
| E081 | M2 | Circulation of water … continues automatically due to density difference between hot and cold water (thermosyphon effect). | Circulation of water … continues automatically, kattar pani aur garm pani ke bich density difference hoti he. | `ADEQUACY` |
| E048 | M2 | "and it 's going to be a $40 billion business in the next 7 years." | “And it’s going to be a 40 crore dollar vyavsay in the next 7 varsh” | `ADEQUACY`, `SWITCH_HIGH`, `SWITCH_LOW`, `SWITCH_BOUNDARY` |
| E018 | M2 | Opening image "% s" | Opening chhavi "%s" | `SWITCH_LOW`, `SWITCH_BOUNDARY` |
| E035 | M2 | Can't copy file over directory | File ko directory par copy nahi kar sakte. | `OK` |

E019 is the kind of failure that matters most. *isskatt* is not a word, and what remains says the
vaccine is given "for 5 years", not "till 5 years of age". E075 is fluent Hindi for a different
sentence: "left the English one alone". E081 writes *kattar pani*, "fanatical water", for
cold water. E048 turns 40 billion into 40 crore, which is 400 million. E035 is what the system is
for, and it is one of ten.

## 6.4.4 The top three causes, and the response to each

A code names a symptom. The three causes below are the mechanisms behind the largest groups of
codes, each with the evidence that it is the mechanism and what the project does about it.

### Cause 1: the backbone hands the English back

*Evidence.* `SWITCH_HIGH` is M1's largest failure: 24 of 50 outputs. Twenty of those contain no
Hindi word at all. Nine are copies by the strict rule of `scripts/copy_rate.py`, four more differ
from the source only in the spacing around punctuation, and seven are light English paraphrases,
three of them with a damaged verb (*looka*, *trya*, *look*). The other four add something to the
English: a stray *milenge*, three function words, numerals spelled in Hindi, or a Devanagari
translation appended after the copy.

*Why it happens.* Nothing in a zero-shot prompt makes an English sentence a wrong answer to
"translate to Hinglish", and until 1 December the project's primary metric made it the best
answer: section 6.5.1 shows the untouched source scoring 62.15 raw chrF++, above every system.

*What fine-tuning did to it.* The full M2 recipe does not copy. Over all 197 test sources,
`copy_rate.py` counts **38 copies for M1 and 0 for M2, at each of the three seeds**. In this
sample `SWITCH_HIGH` falls from 24 outputs to 5. This corrects a reading that section 6.5.3 had
to leave open: its 45 copies in 197 belong to the 500-iteration run, the only M2 file available
when it was written. The ablation's 0.16-epoch arm copies 101 of 197 at seed 13, so a little
training increases copying and the full three epochs remove it.

*Response.* Two parts are done: the model is fine-tuned, and chrF++_hi scores a copy at zero. Two
remain. First, make the copy rate a gate that every hypothesis file must pass before it is
scored, so an undertrained checkpoint cannot be reported again. Second, widen the rule in
`copy_rate.py` to ignore punctuation spacing. It counted 9 of the 13 copies in this sample, so
M1's 19.3% is a lower bound by a wider margin than section 6.5.3 states.

### Cause 2: the Hindi that M2 writes is often wrong or invented

*Evidence.* `ADEQUACY` is M2's largest failure: 28 of 50 outputs, against 17 for M1. This is the
one category where fine-tuning made the count worse, and the paired interval excludes zero. The
two causes are linked. On the 24 sources where M1 handed back English, M2 produced an acceptable
output on 4 and a meaning error on 12. M2 attempts the Hindi that M1 avoided, and gets it wrong
about half the time.

In 15 of the 28, by the coder's notes, the failure is one identifiable Hindi word. Some do not
exist: *isskatt*, *nissamruti*. Others exist and mean something else: *kattar* (fanatical) for
cold, *kram* (sequence) for doom, *shakha* (branch) for pivot, *bimaan ka samaan* (aircraft
goods) for debt, *bacha* (rescue) for saving a file. The rest are dropped clauses, or whole
clauses that do not parse.

*Why it happens.* M2 has learned the shape of code-mixed text faster than the vocabulary to fill
it. Its outputs in this sample have a mean CMI of 26.35 against the corpus value of 25.34, so
it mixes at the human rate. But it was trained on 3,738 pairs, and HinGE's human references
keep about half of each source in English (section 6.5.1 measures a retained share of 0.49 on
the test split). Much of the supervision is therefore on English. The likely reading, which this
study does not test, is that when the model needs a Hindi word it has rarely seen, it assembles
one from subword pieces.

*Response.* Three things, in order of cost.

1. A guard that can be built now: flag any output containing a Hindi token that appears in no
   training reference and no lexicon group, and keep the English word in its place. Keeping the
   English word when unsure is what annotation guidelines v1 ask of a human writer.
2. Human adequacy ratings on the gold set in 298B. chrF++_hi scores character overlap on the
   Hindi that was produced, so a sentence with one wrong content word loses only that word's
   n-grams. *kattar pani* for *thanda pani* is a small loss on the metric and a wrong sentence to
   a reader. No automatic metric in this project measures meaning: COMET was considered and
   excluded because its coverage of romanised Hinglish is uncertain (section 4.4).
3. M3 in 298B, vocabulary extension with continued pre-training on romanised Hindi, is aimed at
   lexical knowledge. This study cannot say whether it will work. It does say what to measure
   when M3 exists: this category, on these 50 sources.

### Cause 3: M2 learned the corpus's way of switching, not a bilingual writer's

*Evidence.* `SWITCH_LOW` goes from 0 outputs in M1 to 8 in M2, and `SWITCH_BOUNDARY` from 3 to 7.
The pattern is an English sentence frame with formal Hindi nouns dropped into it: *Opening
chhavi*, *in the next 7 varsh*, *newer modes of abhivyakti*. Guidelines v1 describe the reverse,
a Hindi frame that keeps English for technical and everyday nouns. M2 does produce that too, as
in *File ko directory par copy nahi kar sakte*, but it also writes *rajnitik pranali* where a
bilingual writer would keep "political system".

*Why it happens.* The corpus does it. *Opening chhavi "% s"* is, word for word, one of HinGE's two
human references for that source. Another reference in this sample reads *OPV can be given to
bachcho till 5 varsh of aayu*. M2 reproduces its training distribution, so a model that fitted
HinGE perfectly would still fail the project's own guidelines on these sentences. The acceptance
bar in this section is stricter than the corpus the model is trained and scored on, and that gap
is a property of the data, not of the adapter.

*Response.* The gold set written under guidelines v1 is the evaluation surface that can separate
"matches HinGE" from "reads as Hinglish"; it stands at 0 of 800 items and is 298B work (section
8). For training, 298B should add conversational-register pairs, or select the HinGE pairs whose
reference has a Hindi frame. Until one of those exists, every score in this report measures
agreement with HinGE's style.

### Smaller, and already fixed: the wrong script

M1 wrote Devanagari in 3 of its 50 outputs and Chinese characters in 2. Over the whole file that
is 12 and 7 of 197. (Section 4.5.6 reports 3 of 197 for Devanagari; that figure is the A100 run,
whose outputs were lost. The file sampled here is the 10 November run.) M2 wrote neither, in any
of 197 outputs at any of three seeds. The taxonomy has no code for a wrong script other than
Devanagari, so the two Chinese outputs are counted under `ADEQUACY` and `FLUENCY`. A `SCRIPT_OTHER`
code is the first change to register before the next round.

## 6.4.5 What the three earlier findings look like in this sample

Sections 4.5 and 6.5 report three things that these categories should be able to see.

| Earlier finding | In this sample |
|---|---|
| Both models copy the source on about one sentence in five (6.5.3) | True of M1: 13 of 50. **Not true of the full M2 recipe: 0 of 50, and 0 of 197.** The M2 figure in 6.5.3 is the undertrained run |
| M1 emits Devanagari, M2 does not (4.5.6) | Confirmed: 3 of 50 against 0 of 50 |
| The tagger leaves about 32% of tokens unresolved, so spelling is hardest to count where it matters (6.5.6) | Confirmed, and worse for the lexicon: its 72 groups cover 109 of the 1,860 output tokens, 5.9%. Spelling codes appear on 6 of 100 outputs |

The third row limits this study. Spelling is the mechanism the project set out to demonstrate,
and it is the category this instrument measures worst. The low spelling counts mean that the
lexicon rarely applies, not that the models spell well. The registered M3 question needs a larger
lexicon before it can be asked.

## 6.4.6 When the system should not be used

Each condition follows from a count above.

1. **Anywhere the meaning has to be right and no Hindi speaker checks the output.** 28 of 50 M2
   outputs change, drop or invent meaning, and 13 of those carry no fluency code, so they do not
   look wrong. The sample contains a vaccination age limit, a sum of money off by a factor of
   100, and an arbitration procedure with "giving reasons" and "in advance" dropped. Health,
   legal and financial text is out.
2. **Chat, social media and other conversational text.** The system is trained on one corpus of
   one register. HinGE's English is administrative and encyclopaedic, with interface strings
   and scripture in this sample, and conversational Hinglish is essentially absent. That is
   where real code-switching is densest, and no result in this report speaks to it.
3. **Numbers, placeholders and interface strings.** M2 changed `"% s"` to `"%s"`, translated
   *Save* as *bacha*, and rewrote a quantity. Nothing protects tokens that must survive
   unchanged.
4. **Unattended, as a source of training data or of references.** At 16% acceptable, its output
   would teach a later model the failures counted here.
5. **M1, the zero-shot backbone, for any purpose as a Hinglish generator.** It returns English
   on about half of its inputs and another script on about one in ten.

What remains is narrow: M2 as a research artefact for studying code-switched generation on
HinGE-style text, with a bilingual reader in the loop.

## 6.4.7 Limits of this study

- **One coder, and agreement is not measured.** The codebook requires a second coder on 30 rows
  and Krippendorff's alpha per code. The overlap sheet is generated and not yet coded. Until it
  is, every count here is one person's judgement, and the boundary between `ADEQUACY` and
  `FLUENCY` in particular is not validated.
- **The blinding is partial.** With two systems whose styles differ this much, a coder can often
  guess the system. The sheet carried no system names and the key was opened only by
  `summarise`.
- **The amendment was made after the outputs existed.** The codes, the sample and the seeds were
  fixed on 9 November. The choice of M1 and M2 was made on 6 December, with both systems already
  scored. It was forced by which systems exist, and the M2 seed is the registered one.
- **One seed and substitute files.** M2 is a re-run of the reported recipe on different hardware.
  M1 is a 4-bit run on a laptop. Neither is the 11 November A100 output, which no longer exists.
- **Fifty sources.** Enough to rank the categories and to see a 20-point difference. Not enough
  to resolve the fluency, script and spelling rows.
- **Reference artifacts are few.** Three acceptable outputs, two from M1 and one from M2, score
  below their system's median sentence chrF++. With ten acceptable outputs in all, this study
  cannot say how often single-reference scoring understates a valid translation.
