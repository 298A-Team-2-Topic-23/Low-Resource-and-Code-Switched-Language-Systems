## A. Project Background and Executive Summary

### 1) Background, need and importance

Roughly 600 million people in South Asia speak some mixture of Hindi and
English. In writing — messaging, reviews, search queries, customer-support
tickets — that mixture is almost never rendered in Devanagari. It is written in
the Roman alphabet, and it is called Hinglish: *"Mujhe kal office jana hai but
meeting cancel ho gayi."*

Three properties make Hinglish hard for systems built on monolingual
assumptions. It is **code-mixed**, switching language inside a single sentence
rather than between sentences [12]. It is **romanized**, so the Devanagari
resources that exist for Hindi do not apply. And it has **no standard
spelling**: one Hindi word has many valid Roman forms, and a tokenizer trained
mostly on English fragments each of them differently.

The practical consequence is that a company deploying a support assistant for
an Indian market sees it fail on the register its users actually write in,
while every benchmark says the model is fine. The failure is invisible because
the benchmarks are monolingual.

### 2) Problem, motivation and goals

**Problem.** A general-purpose large language model, prompted to produce
Hinglish, frequently returns the English input unchanged. We measure this: 19.3%
of our zero-shot baseline's outputs are verbatim copies of the source.

**Motivation.** Whether this is fixable by adaptation — and if so, by *which*
intervention — is an open question with a specific hypothesis attached. The
orthographic-variance hypothesis holds that the tokenizer is a principal
bottleneck: if a model spends many tokens per surface form across spelling
variants, it has less capacity for meaning. We measure that burden directly at
**1.832 tokens per surface form**, with only **27.3%** of variants surviving as
a single token.

**Goals.** (G1) Build a reproducible pipeline from raw corpus to frozen,
leakage-checked splits. (G2) Adapt an open-weight backbone to Hinglish and
measure the gain against a zero-shot baseline over multiple seeds. (G3)
Establish an evaluation harness whose metrics were committed before results
existed. (G4) Reproduce one published number so the harness is calibrated
against external work. (G5) Demonstrate a working prototype.

### 3) Approaches and methods

We take a parameter-efficient adaptation approach rather than training from
scratch, which is the only option within an academic compute budget. The
backbone is Qwen2.5-7B-Instruct; adaptation is QLoRA [5], which quantizes the
frozen base to 4-bit NF4 and trains low-rank adapters [8]. Evaluation uses
chrF++ [13], chosen because character n-grams give partial credit for a spelling
variant where BLEU's exact word match gives none, together with code-mixing
measures from the linguistics literature — the Code-Mixing Index, switch-point
fraction and Multilingual Index [12], [2] — computed by a LinCE-style word-level
tagger [1], [4].

Method discipline matters more than any single choice here, and is the spine of
this report. Splits were frozen before training. Metrics were registered before
results. The ablation's hypotheses and its decision rule were written before any
arm ran. When the primary metric turned out to be invalid, the replacement was
registered with an acceptance test **before** anything was rescored on it.

### 4) Expected contributions and applications

- A **documented metric-validity failure and its repair**, with the anchors that
  detect it. We believe this is the most transferable contribution: any team
  evaluating code-switched generation with a surface-overlap metric is exposed
  to the same defect.
- A **reproducible Hinglish pipeline** whose split manifest regenerates
  byte-identically, with a leakage gate that halts rather than warns.
- A **measured tokenizer burden** for romanized Hindi, quantifying the
  orthographic-variance hypothesis the 298B models are designed to test.
- A **three-seed QLoRA adaptation** with full training curves, compute
  accounting and an ablation over seven arms.

Applications: customer-support triage and reply drafting for Indian markets,
content moderation over code-mixed text, and synthetic data generation for
downstream code-mixed tasks.

### 5) Stakeholders and end users

!TABLE Stakeholders, Their Stake, and How the Project Affects Them
| Stakeholder | Role | Stake and impact |
|---|---|---|
| Hinglish speakers | **End users** | Receive output in the register they write in, or do not. Directly affected by the Devanagari-leakage and copy failures in §VI |
| Product teams in Indian markets | Adopters | Need a measurable quality bar before shipping a code-mixed assistant |
| Course instructor and ISA | Evaluators | Assess method, evidence and individual contribution; have admin access to the Linear board |
| Project team (five members) | Builders | Graded individually on the Linear, Git and demo record |
| NLP research community | Secondary | Reuse of the metric-validity anchors and the released evaluation protocol |
| Annotators (3 internal, 1 external) | Contributors | Author and rate the gold set; their agreement bounds what we can claim |

The end user who matters most for design decisions is the **bilingual reader**,
because every metric in this report is a proxy for their judgement, and §VI
shows exactly where those proxies and that judgement diverge.

### 6) Risks, constraints and assumptions

!TABLE Principal Risks, Constraints and Assumptions
| Type | Statement | Status at submission |
|---|---|---|
| Constraint | GPU access is grant-dependent; no dedicated cluster | **Bound.** 15.441 GPU-hours total; baseline never scheduled |
| Constraint | Full training stack needs Linux + CUDA; team machines are Apple Silicon | **Bound.** `bitsandbytes` ships no arm64 wheel; demo path is separate |
| Risk | Gold set is a large manual workload | **Occurred.** 0 of 800 items; moved to 298B |
| Risk | A single reference per source understates models | **Occurred and quantified.** 2.376 references/source on test |
| Risk | Chosen metric may not measure the target property | **Occurred.** Detected 12/01; see §VI-E |
| Assumption | HinGE's human references are representative Hinglish | **Partly false.** Register is encyclopedic, not conversational |
| Assumption | Published baseline is reproducible | **False.** Unreleased dictionary and split; §IV-F |

Two of these became findings rather than remaining risks, which is why they are
reported in the body rather than hidden in a register.

### 7) Why the timeline is feasible

The schedule is built backwards from four fixed checkpoints (09/10, 10/08,
11/12, 12/08) with the data layer frozen at the second. That ordering is what
made the rest feasible: because splits were frozen on 10/08 and never changed,
every model run after that date is comparable with every other, and no result
had to be discarded for data drift. The one slippage — the baseline — was a
resource failure, not a scheduling one, and §IV-F reports it as such.

## B. Project Requirements

Requirements carry IDs used throughout this report. Each names a metric and the
evidence that settles it.

### 1) Functional requirements

!TABLE Functional Requirements, Metrics and Evidence
| ID | Requirement | Metric | Status |
|---|---|---|---|
| FR-1 | English in, romanized Hinglish out | 100% non-empty; **0** Devanagari codepoints (U+0900–U+097F) | **Partly met.** M2 0/197 on all seeds; M1 leaks 3/197 |
| FR-2 | One-command data pipeline | `make pipeline` exit 0; manifest written | **Met** |
| FR-3 | Leakage gate halts on contamination | Exit code 3, no manifest | **Met** |
| FR-4 | Side-by-side baseline vs adapted output | Both shown for one input | **Met** (§V) |
| FR-5 | One-command scored evaluation | `run_eval.py` writes `results.jsonl` | **Met** |
| FR-6 | Reproducible from a clean clone | Manifest byte-identical; tests pass | **Met.** 413 passed |
| FR-7 | Served interface for a chosen input | HTTP response under 10 s | **Met locally**; not deployed |

### 2) Non-functional requirements

!TABLE Non-Functional Requirements
| ID | Requirement | Metric | Status |
|---|---|---|---|
| NFR-1 | Prototype responds interactively | Generation under 10 s after warm start | **Met.** 2.3–4.4 s |
| NFR-2 | Demo runs without a GPU | 4-bit on Apple Silicon | **Met.** 8.6 s warm start |
| NFR-3 | Every run traceable to config and seed | `run.json` per run with seed, commit, SHA | **Met** |
| NFR-4 | Training fits the compute budget | ≤165 GPU-h | **Met.** 15.441 consumed |
| NFR-5 | Licence compliance for every source | Licence recorded per source | **Met.** Datasheet committed |
| NFR-6 | Deterministic demo | Same input ⇒ same output | **Met.** Greedy, verified |

### 3) Business requirements

Written from the adopter's and end user's perspective rather than the
developer's.

- **BR-1.** *"The assistant should answer in the way my customers write."* An
  adapted model must measurably exceed the zero-shot baseline on code-mixing
  measures, not merely on a translation score.
- **BR-2.** *"I need to know when it will be wrong before I ship it."* The
  project must deliver a failure taxonomy with distributions, and name the
  conditions under which the system should not be used.
- **BR-3.** *"I must not embarrass the brand with the wrong script."* Zero
  Devanagari in romanized output is a release gate, not a preference.
- **BR-4.** *"A result I cannot regenerate is not a result."* Any reported number
  must be reproducible from the repository by someone outside the team.

### 4) Success criteria and KPIs

!TABLE Success Criteria and Key Performance Indicators
| KPI | Business meaning | Target | Outcome |
|---|---|---|---|
| AI-1 | Adaptation beats prompting | **+3 chrF++** over M1, non-overlapping seed bars | **Not evaluable** — defined on the gold set, which has 0 items |
| AI-2 | Results are not luck | 3 seeds with error bars | **Met.** Seeds 13/42/1337 |
| AI-3 | Calibrated against outside work | 1 published number reproduced | **Not met.** §IV-F |
| AI-5 | Human judgement collected blind | Krippendorff α per dimension | **298B.** Blocked on gold set |
| AI-6 | Failures understood | ≥50 cases coded into a taxonomy | **Met.** 100 coded |
| AI-7 | Compute accounted | GPU-hours logged per run | **Met.** 15.441 total |
| DR-10 | Three-column evaluation set | 800 items | **Not met.** 0 of 800 |

Reporting AI-1 as *not evaluable* rather than substituting a convenient proxy is
a deliberate choice. The success criterion was defined on a held-out set that
does not exist; scoring on the training corpus's test split instead would answer
a different question and call it the same one.

## C. Project Deliverables

!TABLE Deliverables by Type, Owner and State at Submission
| Deliverable | Type | Due | Owner | State 12/07 |
|---|---|---|---|---|
| Abstract and presentation | Report | 09/10 | Savalia | Delivered |
| Workbook 1 (§I–II) | Report | 10/07 | Savalia | Delivered |
| Data pipeline, splits, leakage gate | Dev application | 10/08 | Shevkar | Delivered |
| Progress Reports 1–2 | Report | 09/24, 10/22 | Savalia | Delivered |
| Evaluation harness | Dev application | 11/12 | Thomas Lnu | Delivered |
| Baseline reproduction | Report | 11/12 | Thomas Lnu | **Not reproduced** (§IV-F) |
| Models M1, M2, three seeds | Prototype | 11/12 | Waghmare | Delivered |
| Workbook 2 (§III–IV) | Report | 11/11 | Savalia | Delivered |
| Served prototype with interface | Prototype | 11/12 | Singh | **Local only** (§V-B) |
| 800-item evaluation set | Dataset | 12/07 | Savalia | **0 of 800** |
| Failure taxonomy, benchmark table | Report | 12/07 | Savalia, Thomas Lnu | Delivered |
| Final report and presentation | Report | 12/07–08 | All | This document |
| M3, M4, control arms | Dev application | 298B | Waghmare | Planned (§VIII) |
| Blinded human evaluation | Report | 298B | Savalia | Planned |
| Complete application, retraining | Production | 298B | Singh | Planned (§VIII) |

Eight of the eleven 298A deliverables landed as written. The three that did not
— the baseline, the cloud deployment and the evaluation set — are each reported
in the section that owns them rather than summarized away here.

## D. Technology and Solution Survey

### 1) Candidate technologies by class

!TABLE Technology Survey by Class, With Adoption Decision
| Class | Candidates | Key features | Decision |
|---|---|---|---|
| Backbone | Qwen2.5-7B-Instruct; Llama-3-8B; mBART-50; IndicTrans2 | Open weights; Devanagari in vocabulary; 4-bit laptop inference | **Qwen2.5-7B.** Permissive licence, emits Devanagari, runs 4-bit on a team laptop |
| Adaptation | Full fine-tune; LoRA [8]; **QLoRA** [5]; prompting | Trainable fraction; memory; reversibility | **QLoRA.** 1.06% trainable; fits 40GB |
| Vocabulary | Frozen; extension + CPT [23]; romanization [9] | Fertility reduction; retraining cost | **Frozen in 298A**, extension is M3 |
| Tokenizer study | SentencePiece; BPE; byte-level | Fertility; variant burden | **Measured, not replaced** |
| Metric | BLEU; **chrF++** [13]; COMET [16]; CMI/SPF [12] | Variant tolerance; reference need | **chrF++ primary**, superseded (§VI-E) |
| Synthetic data | Back-translation [20]; GCM toolkit [18]; linguistic-theory generation [14] | Grammaticality; controllability | **Deferred to M4** |
| Serving | FastAPI + vLLM; MLX + stdlib HTTP | GPU need; cold start | **MLX.** No GPU at demo time |
| Warehouse | SQLite; DuckDB; Postgres | Zero-config; portability | **SQLite.** Committed, no server |

### 2) Comparison of approaches

The decisive axis was not accuracy but **attributability**. Prompting is free
and needs no infrastructure, but a prompted backbone is not an adapted model and
cannot answer whether adaptation helps. Full fine-tuning answers it but costs
more than the entire project budget for one run. QLoRA answers it at 1.06%
trainable parameters, and — because adapters are separable artifacts — makes an
ablation feasible: seven arms in 11.613 GPU-hours, which would have been
impossible with full fine-tunes.

Against vocabulary extension [23] and romanization [9], both of which target the
tokenizer bottleneck directly, QLoRA is the weaker instrument: it cannot change
fertility. That is precisely why vocabulary extension is M3 and why the controls
in §VIII are designed to separate *vocabulary* from *extra compute*. Choosing
QLoRA first is a sequencing decision, not a claim that it is the best answer.

## E. Literature Survey of Existing Research

### 1) Classification and contributions

We group the 23 works cited here into five classes.

**Code-switching theory and measurement.** Poplack [12] establishes the
typology and the constraint that switching is rule-governed, which is why
switch-point fraction is a meaningful measure rather than a noise statistic.
The LIDES manual [2] standardizes the coding scheme we follow; Goh and
Barabási [7] supply the burstiness statistic used in §III-F. Das and Gambäck
[4] and the LinCE benchmark [1] define word-level language identification, the
operation our tagger implements. *Contribution to this project:* these give us
measures whose meaning is independent of any model.

**Resources for Hindi–English.** HinGE [21] is our supervision: 1,976
English–Hindi pairs with 4,799 human Hinglish references. HinglishEval [22]
provides the shared-task framing — and a cautionary result, since we measured
its released splits to overlap 78.1% and therefore derive our own. IIT Bombay
[11], Samanantar [15] and Dakshina [19] are candidate extensions for 298B.

**Parameter-efficient adaptation.** LoRA [8] and QLoRA [5] are the methods we
use. Csaki et al. [3] and Yamaguchi et al. [23] address adapting pretrained
models to new languages and expanding vocabulary with very little target text;
RomanSetu [9] is the closest prior work to our setting, unlocking multilingual
ability through romanization. *Contribution:* [23] and [9] are the direct
intellectual sources of M3.

**Evaluation.** chrF++ [13] is our primary-metric family; COMET [16] was
considered and rejected for 298A because it has no Hinglish-trained variant.
Krippendorff [10] supplies the agreement statistic for the human study.

**Synthetic code-mixed data.** Pratapa et al. [14], the GCM toolkit [18] and
back-translation [20] are the candidate generators for M4; Rijhwani et al. [17]
informs handling of out-of-lexicon tokens.

### 2) Comparison among relevant works

!TABLE Comparison of the Most Directly Relevant Prior Work
| Work | Problem | Method | Data | Reported result | Relevance |
|---|---|---|---|---|---|
| Srivastava & Singh [21] | Hinglish generation and evaluation | Corpus construction + human refs | HinGE | 4,803 refs (we count 4,799) | **Our supervision** |
| Gahoi et al. [6] | English→Hinglish MT | Dictionary substitution + MT | MixMT 2022 | **ROUGE-L 0.617, Table 2 row 3** | **Our reproduction target** |
| Srivastava & Singh [22] | Quality estimation of synthetic code-mix | Shared task | HinglishEval | — | Splits overlap 78.1%; we re-derive |
| Husain et al. [9] | Multilingual ability via romanization | Romanize + CPT | Indic | Gains over Devanagari baselines | Motivates M3 |
| Yamaguchi et al. [23] | Vocabulary expansion with 0.01GB | Vocab extension + CPT | Multi | Fertility ↓ with small data | Method for M3 |
| Dettmers et al. [5] | Efficient fine-tuning | 4-bit NF4 + LoRA | — | Near full-FT quality | **Our M2 method** |
| Pratapa et al. [14] | LM for code-mixing | Theory-based synthetic data | Hi–En | Perplexity gains | Candidate for M4 |

### 3) The baseline we set out to reproduce

As the course requires, we name one published number. **Gahoi et al. [6],
"GUI at MixMT 2022", Table 2, row 3: ROUGE-L 0.617** on the WMT22 MixMT
Subtask-1 English→Hinglish task. Every model we build was to be measured against
it.

We did not reproduce it. §IV-F reports the attempt and the three obstacles —
chief among them that of the 0.226 ROUGE-L separating row 1 from row 3,
**0.133 comes from a dictionary that was never released**. A reproduction target
whose principal component is unpublished is unreachable in principle, not merely
unreached, and finding that out is itself a result about the reproducibility of
the subfield.
