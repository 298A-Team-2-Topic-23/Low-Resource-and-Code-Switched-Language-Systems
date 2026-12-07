## A. Data Management Plan

### 1) Sources, collection and licensing

All supervision is public and obtained by script, not by hand. `scripts/fetch_data.py`
downloads each source and records its SHA-256, byte count and licence in
`data/raw/MANIFEST.json`, so a result can always be traced to the exact bytes
that produced it.

!TABLE Data Inventory With Licence and Use in This Project
| Source | Content | Quantity | Licence | Use |
|---|---|---|---|---|
| HinGE [21] | En–Hi pairs with human Hinglish | 1,976 pairs; **4,799** refs; 1,591,630 bytes | CC-BY-NC-4.0-equivalent | **Primary supervision** |
| HinglishEval [22] | Shared-task splits | — | Research use | Rejected: 78.1% split overlap |
| IIT Bombay [11] | En–Hi parallel | — | CC-BY-NC | 298B extension |
| Samanantar [15] | 11-language parallel | 1 shard checked | CC0 | 298B; 13.7% contamination found |
| Dakshina [19] | Romanization lexicon | — | CC-BY-SA-4.0 | 298B |
| Team gold set | Three-column eval set | **0 of 800** | Team-authored | Not delivered |

The HinGE licence is unstated upstream; we treat it as non-commercial and the
datasheet records that assumption rather than asserting a permission we cannot
evidence.

### 2) Storage, access and versioning

Raw corpora are **not** committed — they are fetched and verified by SHA-256.
Derived artifacts are committed: the split manifest, statistics, figures and
scored runs. The warehouse is SQLite, so it needs no server and travels with
the clone.

Dataset versioning is the split manifest,
`data/processed/manifests/hinge_split_manifest.json`, which records a SHA-256
and the record identifiers for each split. Regenerating it from the raw corpus
with seed 42 produces a **byte-identical** file, and nightly CI re-verifies the
hashes. A result therefore maps to an exact data revision, which is the property
§VII depends on.

### 3) Privacy, ethics and governance

HinGE is drawn from public encyclopedic text and carries no direct identifiers,
so there is no personal data to protect. The ethical exposure is elsewhere and
is reported in §III-F: the corpus does not record annotator region or first
language, so we cannot say whose Hinglish this is. A system trained on it may
systematically favour one regional register, and we have no way to detect that
from the data we hold. Collecting annotator demographics is a 298B requirement
for the gold set.

Backups are the Git remote plus the artifact set; access is the five-member
GitHub organization with the instructor and ISA as Linear admins.

## B. Project Management Plan

### 1) Business problem framing and stakeholder analysis

The operational problem is that quality for code-mixed input is unmeasured, so
teams ship on monolingual benchmarks and discover the gap from users. The
project's value is a measurable bar: the end user gets output in their own
register, the adopter gets a number they can gate a release on.

### 2) Business requirements and success criteria

Covered as BR-1 to BR-4 and the KPI table in §I-B. Success from the business
side is BR-2 — knowing in advance where the system fails — and that is the one
we delivered most completely (§VI-D), while the technical criterion AI-1 is the
one we could not evaluate.

### 3) Project development methodology

We follow a CRISP-DM-shaped lifecycle adapted for an intelligent-system build,
run as two-week Linear cycles anchored to the four course checkpoints.

!TABLE Development Lifecycle Phases and Activities
| Phase | Activities | Exit condition | Checkpoint |
|---|---|---|---|
| Business understanding | Problem framing, requirements, KPIs | Requirements table with metrics | 09/10 |
| Data understanding | Licence audit, EDA, contamination check | Datasheet; statistics committed | 10/08 |
| Data preparation | Clean, group, split, leakage gate | **Manifest frozen** | 10/08 |
| Modeling | QLoRA adaptation, three seeds, ablation | Adapters banked with run contracts | 11/12 |
| Evaluation | Harness, metrics, bootstrap, failure study | Metrics registered **before** results | 11/12 |
| Deployment | Local serving prototype | Live demo on audience input | 11/12 |

The feedback loop that mattered was evaluation → data understanding: the
tokenizer study run during the evaluation phase invalidated the primary metric
and sent us back to re-register it (§VI-E). An iteration that revises the
measuring instrument is uncomfortable but is the loop working as intended.

### 4) Project organization plan

The work breakdown decomposes into four phases, each into work packages with a
single named owner. Linear enforces this: every issue has one assignee — never
a group, never unassigned — plus an estimate, cycle and label.

!TABLE Work Breakdown Structure, Owners and Dependencies
| WP | Work package | Owner | Depends on |
|---|---|---|---|
| 1.1 | Repository, Linear, pinned environment | Singh | — |
| 1.2 | Licence audit and datasheet | Shevkar | 1.1 |
| 2.1 | Ingest, clean, group, split, leakage gate | Shevkar | 1.2 |
| 2.2 | Warehouse, monitor, nightly CI | Waghmare | 2.1 |
| 2.3 | Tokenizer and code-mixing statistics | Waghmare | 2.1 |
| 3.1 | Evaluation harness and metrics | Thomas Lnu | 1.1 |
| 3.2 | Bootstrap and pre-registered decision rule | Thomas Lnu | 3.1 |
| 3.3 | Annotation guidelines, gold set | Savalia | 1.2 |
| 4.1 | M1 zero-shot and M2 QLoRA, three seeds | Waghmare | **2.1, 3.1** |
| 4.2 | Ablation over seven arms | Savalia | 4.1 |
| 4.3 | Baseline reproduction | Thomas Lnu | 3.1 |
| 5.1 | Serving prototype and interface | Singh | 4.1 |
| 5.2 | Failure study | Savalia | 4.1, 3.1 |
| 6.1 | Reproducibility audits | Shevkar | all |

**Sequencing and its reasoning.** WP 4.1 is the hinge: it cannot start until the
splits are frozen (2.1) *and* the harness exists (3.1), because training against
unfrozen data or scoring with an unwritten metric produces results that cannot
be compared later. Everything downstream — ablation, failure study, prototype —
depends on 4.1. This is why the data and evaluation layers were deliberately
front-loaded into the first two checkpoints even though they produce no visible
model output.

### 5) Scope management and prioritization

Must-have: frozen pipeline, one adapted model with seeds, harness with
registered metrics, working prototype. Should-have: ablation, failure study,
baseline. Nice-to-have: gold set, human study, cloud deployment.

The prioritization held under pressure, which is the only real test of one. When
compute and calendar ran short, the nice-to-have items are precisely the ones
that did not land — and the must-haves all did.

### 6) Risk, issue and change management

The risk register is §I-A-6. The two realized risks were handled by changing the
report, not by hiding them: the metric defect produced a registered replacement
with an acceptance test, and the unreproducible baseline produced §IV-F.

One governance issue recurred and is worth naming: **issues were repeatedly
marked Done without a linked artifact.** It was raised as a Linear issue in
October, and audited again on 12/07, when five of eight recently-closed issues
proved to have no artifact on `main`. The durable fix is mechanical — a
pre-submission check that compares the board against the assembled report — and
is specified in §VIII.

### 7) Communication, review and feedback

Weekly team sync, two Team Meetings with live demos, decisions recorded as ADRs
in `DECISIONS.md`, and a Definition of Done in `CONTRIBUTING.md`: an issue closes
only with a linked artifact — a pull request, dataset version, run contract or
generated report.

### 8) Applied project management

The clearest instance of management serving the problem rather than the artifact
is the compute conflict. Arm estimates summed to **177 GPU-hours** against a
**145-hour** cap written in Workbook 1. Rather than silently overspend or
silently descope, the conflict was resolved by re-planning to **154 against a
revised 165-hour cap** with an 11-hour reserve, with the decision and its
reasoning recorded. No arm was dropped. §VIII still runs on that table.

## C. Project Resource Requirements and Plan

!TABLE Resources, Specification, Cost and Justification
| Resource | Specification | Cost | Justification |
|---|---|---|---|
| Training GPU | **A100-SXM4-40GB**, hosted | Colab Pro+ subscription | 7B at 4-bit + LoRA fits 40GB; M1/M2 cost 1.508 h |
| Ablation GPU | **L4 24GB**, hosted | same | Seven arms, 11.613 h |
| Demo machine | Apple M4, 16GB | Team-owned | 4-bit MLX inference, no GPU needed |
| CI | GitHub Actions | Free tier | Nightly pipeline and hash re-verification |
| Frameworks | PyTorch, PEFT, bitsandbytes, MLX | Open source | QLoRA path is Linux+CUDA; MLX is the laptop path |
| Evaluation | sacreBLEU, rouge-score, jiwer | Open source | chrF++, BLEU, ROUGE-L, WER |
| Storage | SQLite + Git | Free | No server; warehouse travels with the clone |
| Tracking | Linear | Course-provided | Instructor and ISA as admins |

**Stated plainly:** there is **no confirmed university GPU allocation.** The
request was raised in September and remained unconfirmed; M1, M2 and the
ablation all ran on hosted Colab instances instead. We do not report a dollar
figure per GPU-hour because the provider's pricing page requires an
authenticated session and we did not record a verified rate — an unverified
number in a cost table is worse than an acknowledged gap.

The budget gap was closed by **reducing scope to one trained model in 298A** —
which is also what the course plan calls for — and by using 4-bit quantization
so that the laptop path needs no GPU at all.

## D. Project Schedule

!FIG reports/figures/fig2_4_1_gantt.png | Project schedule. Tasks, owners and deliverable dates against the four course checkpoints.

!FIG reports/figures/fig2_4_2_pert.png | Dependency (PERT) view. The critical path runs through the frozen splits and the evaluation harness into model training.

Both figures are generated from one task list rather than drawn by hand, so the
Gantt and the dependency view cannot disagree.

**Critical path.** Licence audit → ingest and clean → **freeze splits (10/08)** →
model training → evaluation → failure study → report. The harness (WP 3.1) joins
this path at training because a model cannot be scored without it.

**What a delay costs.** A slip in freezing the splits delays every model run and
invalidates any run already made, because results from different split revisions
are not comparable — this is the one dependency with no recovery path, which is
why it was placed at the earliest checkpoint that could carry it. A slip in the
harness delays scoring but not training. A slip in the gold set, as happened,
costs the headline success criterion but blocks nothing else, which is why it
was correctly the lowest priority of the three.

**Why the schedule was realistic.** It allocated the first two of four
checkpoints to data and evaluation infrastructure and only the third to
modeling. That front-loading is unusual and was deliberate: it meant the one
trained model had a frozen benchmark and a registered metric waiting for it, and
it is the reason that a late metric failure could be repaired by rescoring
rather than by retraining.
