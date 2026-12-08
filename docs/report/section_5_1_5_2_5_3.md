# 5. Prototype and System Implementation

Linear **298-97**. **Written by** Waghmare, Sarvesh — drafted 7 December from committed artifacts
and from a live run of the prototype on that date — and **reviewed and confirmed by** and from a live run of the prototype on that date — and **reviewed and confirmed bearsal evidence it
cites. Singh confirms the deployment position in §5.2: there is no cloud deployment.

298A is not a planning semester. Everything below describes software that runs today; every
timing and every model output in §5.3 was measured on 7 December 2026 on an Apple M4 laptop and
is reproducible with the commands in §5.2.

## 5.1 System architecture

Five layers, left to right. The first three are drawn in
[`fig4_2_1_platform.png`](../../reports/figures/fig4_2_1_platform.png),
[`fig4_2_2_ml_dataflow.png`](../../reports/figures/fig4_2_2_ml_dataflow.png) and
[`fig3_1_lineage.png`](../../reports/figures/fig3_1_lineage.png) (Workbook 2 §4.2, 298-67). The
**serving layer is absent from all three diagrams**, because it was built after they were drawn;
the table below is the authoritative component list and includes it.

| Layer | Component | Responsibility | Runs on |
|---|---|---|---|
| Ingestion | `scripts/fetch_data.py`, `data/raw/MANIFEST.json` | Fetch HinGE; record licence and SHA-256 per source | Laptop / CI |
| Pipeline | `lrcs.data` — ingest, clean, split, EDA | Four stages to a frozen, source-disjoint split; LinCE-style tagging | Laptop / CI |
| Pipeline | **Leakage gate** | Exits **3** and writes no manifest if any test source appears in train | Laptop / CI |
| Warehouse | `scripts/load_warehouse.py`, `monitor_pipeline.py` | SQLite warehouse, six demo queries, drift monitor | Laptop / CI |
| Model | `models/train_qlora.py` | QLoRA fine-tune: NF4, rank 32, alpha 64, seven projections | **A100-SXM4-40GB** |
| Model | `models/adapters/<run_id>/` | Immutable adapters, one directory per run | Disk |
| Evaluation | `evaluation/run_eval.py` | chrF++_hi and secondaries, paired bootstrap, `DECISION_RULE` | Laptop / CI |
| **Serving** | **`scripts/serve_demo.py`** | **Loads base model + M2 adapter, serves HTTP on `127.0.0.1:8000`, scores each output** | **Presenting laptop** |
| **Interface** | **the page served by `serve_demo.py`** | **Textarea, one button, M1 and M2 side by side with CMI, SPF and tagger coverage** | **Browser, same laptop** |

Two architectural choices are worth naming because they constrain everything above.

**The serving layer reads its prompt from the training manifest, not from source.**
`serve_demo.py` loads the system prompt and user template from `data/sft/hinge/manifest.json` and
**refuses to start if that file is absent** rather than guessing. A different prompt is a
different measurement, so the demo cannot silently drift from what the model was trained against.

**The adapter served is not the adapter reported.** The demo serves
`m2_qwen7b_seed42_it500`, the MLX laptop run, because that is the adapter on the presenting
machine. The project's reported M2 is the A100 NF4 three-seed run. They score differently — 57.808
against 51.683 raw chrF++ — and the served one code-switches less. The page says so on screen.
**No number from the demo is quoted anywhere in this report as an M2 result.**

## 5.2 Deployment

**The prototype is not deployed to the cloud. It runs on the presenting laptop and serves to
localhost.** There is no URL for a reader to visit.

This is stated plainly because the alternative is implying a deployment that does not exist.
Linear **298-56**, "deploy a thin-slice prototype to the cloud", is **marked Done but is not
done**: `serve_demo.py` prints *"Not cloud-deployed; 298-56 remains open"* on every startup, and
the served page repeats it. It has been reopened and moved to 298B, and Appendix A records it as unfinished work;
`reports/audit/board_reconciliation_2026-12-07.md` records the same class of defect across five
other issues.

The exact commands another team runs from a clean clone, **run on 7 December 2026**:

```
python3 -m venv .venv && .venv/bin/pip install mlx-lm
make demo          # M1 and M2, http://127.0.0.1:8000
make demo-light    # M2 only, about half the memory
```

Measured on an Apple M4 with the weights already in the Hugging Face cache:

| Step | Measured |
|---|---|
| M2 (base + adapter) load | **4.0 s** |
| M1 (base) load | **4.6 s** |
| **Warm start, both models** | **8.6 s** |
| First generation after start | **6.5 s** |
| Each generation after that | **2.3 – 4.4 s** |
| Weights on disk | ~4.2 GB, shared by both models |

**Three gotchas, each of which has bitten someone.**

1. **The interpreter.** `make demo` needs `mlx_lm`, which lives in `.venv`, not in the system
   Python. The Makefile resolves this and prints an install hint if it cannot — but on this
   machine it resolved to a Homebrew Python 3.11 that does **not** have `mlx_lm`, and the server
   hung rather than printing the hint. **Pass the interpreter explicitly when presenting:**
   `make demo DEMO_PYTHON=.venv/bin/python`.
2. **The first generation is slow, and worse under memory pressure.** 6.5 s in isolation, but
   measured at **58.9 s** for the first M1 generation through the HTTP path with both models
   resident. Send one throwaway request before the audience arrives. §5.3 says the same thing in
   stronger terms.
3. **A cold dependency install is minutes, not seconds** — 5.7 minutes in the November rehearsal.
   Install the night before.

Both models at 4-bit are roughly 8.4 GB of weights together; on a 16 GB machine use
`make demo-light`.

## 5.3 Demonstration evidence

**Nothing is mocked.** Every output below was generated at request time by a model loaded from
disk — no cache, no canned answers, no fallback string. Decoding is greedy, so the same input
gives the same output: `Please submit your assignment before Friday.` was run twice and returned
**byte-identical** text both times.

Scoring is done by the same tagger `scripts/score_codemixing.py` uses, so CMI and switch-point
fraction here are the same measurement as §6.

### What the system does well

| Input | Model | Output | CMI | Coverage |
|---|---|---|---|---|
| *Please submit your assignment before Friday.* | M1 | Please submit your assignment before Friday. | **0.00** | 0.86 |
| | **M2** | Please submit your assignment Friday **tak**. | **16.67** | 0.86 |
| *I was waiting for the bus but it never came.* | M1 | I was waiting for the bus but it never came. | **0.00** | 0.82 |
| | **M2** | I was waiting for the bus but it never **aaya**. | **11.11** | 0.82 |

The demonstrable point is **not** that M2 produces Hinglish. It is that **M1 frequently does not
code-switch at all** — it returns the English input unchanged, scoring CMI 0.00 — while M2 moves
the code-mixing measures toward the human references.

### What the system does badly, which is the part worth showing

A prototype that only works on rehearsed inputs does not count, so three inputs outside the
training register were run. **All three fail, and they fail in different ways.**

| Input | Model | Output | What failed |
|---|---|---|---|
| *Install the standard and TSC pumps.* | **M1** | इनस्टॉल करे स्टैंडर्ड और TSC पप्म्स। | **Devanagari output** — violates FR-1's hard constraint of zero Devanagari codepoints. Tagger coverage collapses to **0.04**, 22 tokens unresolved, and SPF returns **None**: the measurement fails too |
| | M2 | Install the standard and TSC pumps. | Copies the English through unchanged, CMI 0.00 — the copy failure §6.5 measures at 22.8% |
| *Honestly bro that movie was lowkey a trainwreck…* | M1 and M2 | *(input returned verbatim, both models)* | Both copy. CMI **0.00**. Slang and conversational register are outside HinGE entirely |
| *Je voudrais reserver une table pour deux personnes.* | **M2** | Je voudrais reserver **ek** table **for two persons is din**. | Keeps the French, inserts Hindi function words — and scores **CMI 25.0, the highest of the session.** The metric rewards the worst output on the page |

That last row is the project's headline finding reproduced live in one request: a code-mixing
measure that scores a broken French-Hindi-English hybrid **above** a correct Hinglish rendering of
an English sentence. It is the same class of defect as the chrF++ inversion in §6.5, visible
without a single table.

**Nothing here is a surprise to the team, and that is the point:** these inputs were chosen in
advance, run, and recorded, so the failure shown on slide 10 is a rehearsed one.

### Stated plainly, what is not real

- **No cloud deployment.** §5.2.
- **The served adapter is not the reported model.** §5.1.
- **The tagger is lexicon-driven.** A Hindi word outside the 323-marker lexicon is tagged `other`
  and never enters CMI. The page shows coverage beside every score so the gap is visible instead
  of silently wrong — which is exactly what the technical input above exposes at coverage 0.04.
- **One correction to the repository made while writing this section.** The docstring of
  `scripts/serve_demo.py` used *"I was waiting for the bus but it never aaya."* as its worked
  example of that gap, claiming the sentence scores CMI 0.00 because `aaya` is not in the
  lexicon. Measured on 7 December, `aaya` **is** one of the 323 markers, it is correctly tagged
  `lang2`, and the sentence scores **CMI 11.11**. The docstring was stale; it has been corrected
  in the same pull request as this section. The gap it describes is real — the technical input
  demonstrates it — but that sentence had stopped being an example of it.

### Prior rehearsal evidence

`reports/rehearsals/2026-10-07/` and `reports/rehearsals/2026-11-11/` hold two clean-clone
records with per-step exit codes and timings. **They rehearsed the no-GPU fallback path, not this
demo** — the November README is explicit that it produced *"no model outputs: none exist on real
data"*. They are cited here as evidence that the clone-and-run path works, not as evidence for
§5.3's outputs, which were measured directly on 7 December.
