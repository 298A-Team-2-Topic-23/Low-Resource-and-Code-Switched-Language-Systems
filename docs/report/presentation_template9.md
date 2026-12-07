# Template 9 — Conference Day deck

Linear **298-98**. **Author:** Waghmare, Sarvesh — assembled 7 December 2026 from the committed
sections. **Owner:** Singh, Prakhar Kumar. Session: **Tuesday 8 December**.

Eleven slides, one named owner each. The template ends with *"Q&A. Each member answers on their
own work"*, so the owner of a slide is the person who did the work on it, not the person who
speaks best. **Slide 10 was rehearsed end to end on 7 December** and the measured outputs are
below, including the deliberate failure.

| # | Slide | Owner |
|---|---|---|
| 1 | Title and the one-line result | Singh |
| 2 | Background | Savalia |
| 3 | System architecture | Singh |
| 4 | Model strategy | Waghmare |
| 5 | Benchmark results | Thomas Lnu |
| 6 | Ablation | Thomas Lnu |
| 7 | Failure study | Savalia |
| 8 | Where the system loses | Waghmare |
| 9 | Reproducibility | Shevkar |
| 10 | **Live prototype** | Singh |
| 11 | 298B plan | Shevkar |

---

## Slide 1 — Title · Singh

**Low-Resource and Code-Switched Language Systems**
An Adaptation and Evaluation Framework for Hindi–English (Hinglish) Generation
Team 2 · Topic 23 · Section 11

> **Our primary metric was ranking English retention above human translation. We caught it,
> documented it, and re-registered.**

*Notes.* Lead with this, not a score. The English source, submitted untouched, scored **62.15**
raw chrF++ — above every system we built and above a human translator at **33.90**. That is the
most interesting sentence we have.

## Slide 2 — Background · Savalia

- Hinglish is **Romanized**, has **no standard spelling** (`nahi` / `nhi` / `nahin`), and switches
  language mid-sentence.
- Supervision: **HinGE** — 1,976 English–Hindi pairs, 4,799 human Hinglish references.
- Why BLEU fails here: exact word match gives **no credit** for a spelling variant.
- So: character n-grams, plus code-mixing measures (CMI, SPF, M-index) borrowed from linguistics.

*Notes.* The paper reports 4,803 references; counting off the released file gives 4,799. We
recorded the four-item discrepancy rather than resolving it silently.

## Slide 3 — System architecture · Singh

Five layers: **ingestion → pipeline → model → serving → interface.**

- Frozen, **source-disjoint** splits: **3,738 / 468 / 468**, seed 42.
- **Leakage gate exits 3 and writes no manifest** — never bypassed.
- Re-deriving the manifest produces a **byte-identical** file; nightly CI re-verifies the hashes.
- Serving: `scripts/serve_demo.py` loads base + adapter, serves `127.0.0.1:8000`, scores each
  output with the same tagger as the report.

Figures: `fig4_2_1_platform.png`, `fig4_2_2_ml_dataflow.png`, `fig3_1_lineage.png`.

*Notes.* The released HinglishEval splits overlap **78.1%**, which is why we derive our own.

## Slide 4 — Model strategy · Waghmare

| | |
|---|---|
| Base | Qwen2.5-7B-Instruct |
| M1 | zero-shot, no training |
| **M2** | **QLoRA fine-tune** — NF4 double quantisation, rank 32, alpha 64, seven projections |
| Trainable | **80,740,352 params — 1.06%** |
| Seeds | 13 / 42 / 1337, 351 steps each |
| Hardware | **A100-SXM4-40GB**, 1.277 GPU-h for three seeds |

Loss is **masked to the completion**, so the prompt is not trained on.

*Notes.* Six configurations were specified in §4.1; one was trained in 298A, by plan. M3, M4 and
the two controls are 298B.

## Slide 5 — Benchmark results · Thomas Lnu

| System | raw chrF++ | Seeds | Hardware |
|---|---|---|---|
| **FLOOR** — English untouched | **62.149** | — | — |
| M1 zero-shot | 40.666 ± 0.000 | 1 (greedy) | A100 |
| M1 five-shot | 38.474 | 1 | A100 |
| **M2 QLoRA** | **51.683** | 3 | A100 |
| Human reference | 33.90 | — | — |
| mBART baseline | **not run** | — | §4.6 |

**Read every number against the 62.149 floor.** M2 is **10.5 points below doing nothing.**

*Notes.* M1's ± 0.000 is greedy decoding, not stability. Few-shot makes M1 worse on every metric.

## Slide 6 — Ablation · Thomas Lnu

Seven arms on an L4, frozen **before** any arm ran. Both pre-registered predictions **SUPPORTED**.

- The decision rule is a **constant beside the numbers it judges** (`DECISION_RULE`).
- `meets_success_bar` returns **`None`** at one seed — a single-seed arm cannot be awarded a
  verdict by accident. Three arms are therefore reported as **unmeasured, not null**.
- **Every full arm's validation loss bottomed at step 225 of 351**, and the reported adapters are
  the step-351 checkpoints. `load_best` missed promotion by **0.022**.

*Notes.* We are reporting a checkpoint we have evidence against, and a better one we cannot claim.

## Slide 7 — Failure study · Savalia

100 outputs, coded blind, system names hidden, key opened only by `summarise`.

| | M1 | M2 |
|---|---|---|
| Switching failures | **0.52** | **0.28** |
| Adequacy failures | 0.34 | 0.56 |
| Acceptable | 0.04 | **0.16** |

M1 − M2 switching difference **0.24**, CI **[0.04, 0.44]** — M2 code-switches better and is
wrong more often about meaning.

*Notes.* One coder. Agreement is **not** measured — the 30-row overlap sheet is generated and
uncoded. Say it before you are asked.

## Slide 8 — Where the system loses · Waghmare

**The inversion, in one row.** The `epochs_016` ablation arm beats the reference on **all five**
surface metrics — raw chrF++ **+5.390**, BLEU **+17.219**, ROUGE-L, TER, WER — and **loses
chrF++_hi by 13.293**, CI **[−14.938, −11.619]**, p **1.0000**.

It wins by **keeping more English**.

- Measured copy rates: **M1 19.3%**, **M2 22.8%** of outputs returned verbatim.
- chrF++_hi masks source-retained tokens, so untouched English scores **0 by construction**.
- Validity rule, registered before scoring: accept only if **CEILING > SHUFFLE** → **24.311 >
  9.416**, accepted.

*Notes.* This is the project's defensible finding and it only exists because the losing run was
kept rather than deleted.

## Slide 9 — Reproducibility · Shevkar

- Audited from a **fresh clone, twice** — 9 November and 5 December.
- Frozen manifest re-derives **byte-identically**; leakage gate passes; nightly CI re-checks.
- **413 tests pass**, 5 skipped.
- Every run carries seed, commit, GPU-hours and data SHA (`common/run_contract.py`).

**Stated plainly:** no external team cloned and ran this repository. The template asks for one;
we do not have one, and we cite our own clean-clone runs instead.

*Notes.* A documented absence beats a vague claim.

## Slide 10 — Live prototype · Singh · **REHEARSED**

> **Before the session: start the demo, send one throwaway request, leave it running.**

```
make demo DEMO_PYTHON=.venv/bin/python     # http://127.0.0.1:8000
```

Measured 7 December: warm start **8.6 s**, first generation **6.5 s**, later generations
**2.3–4.4 s**. **The first generation through the server took 58.9 s under memory pressure** —
this is why you warm it up before anyone is watching.

**Part 1 — the audience picks the input.** Expected behaviour, measured:

| Input | M1 | M2 |
|---|---|---|
| *Please submit your assignment before Friday.* | returns it unchanged, **CMI 0.00** | *…assignment Friday **tak**.* **CMI 16.67** |
| *I was waiting for the bus but it never came.* | unchanged, **CMI 0.00** | *…it never **aaya**.* **CMI 11.11** |

The point is **not** that M2 produces Hinglish. It is that **M1 often does not code-switch at
all.**

**Part 2 — the deliberate failure. Use this input:**

> **Install the standard and TSC pumps.**

Measured result — **both models fail, differently, and so does the measurement**:

- **M1 emits Devanagari:** `इनस्टॉल करे स्टैंडर्ड और TSC पप्म्स।` — violating FR-1's hard
  constraint of zero Devanagari codepoints.
- **M2 copies the English through unchanged**, CMI 0.00 — the copy failure slide 8 measures.
- **Tagger coverage collapses to 0.04**, 22 tokens unresolved, and **SPF returns `None`**. The
  metric is reporting on almost nothing.

**Backup failure, if you want the sharper one:** *"Je voudrais reserver une table pour deux
personnes."* → M2 returns *"Je voudrais reserver **ek** table **for two persons is din**."* and
scores **CMI 25.0 — the highest of the session.** The metric rewards the worst output on screen.
That is slide 8's finding, live, in one request.

*Notes.* Say before you run it: **nothing is mocked**, greedy decoding, no cache — run the same
sentence twice and it matches. And say it is **not cloud-deployed**: it runs on this laptop
(298-56 is open). The adapter served is the MLX laptop run, **not** the A100 model on slide 5.

## Slide 11 — 298B plan · Shevkar

**Build order and compute**, against a 165 GPU-hour cap, 154 planned, 11 in reserve:

| Order | Arm | GPU-h |
|---|---|---|
| 1 | mBART baseline | 15 |
| 2 | **M3** vocabulary extension | 36 |
| 3 | Control B | 11 |
| 4 | Control A | 20 *(risk: 36)* |
| 5 | M4 synthetic | 25 |

Carried forward honestly: **M3/M4 never built** (on plan), **baseline never run**, **gold set
0 of 800**.

**The one result 298B should report:** whether vocabulary extension — not just extra compute or
extra data — improves chrF++_hi on frozen HinGE test. That is M3 vs M2 vs Control A vs Control B
under one decision rule.

*Notes.* The retraining design (trigger, versioning, evaluation gate, rollback) is written in
§8.5 and did not exist before this report.
