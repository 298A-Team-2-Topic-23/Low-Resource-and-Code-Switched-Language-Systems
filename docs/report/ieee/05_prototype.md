## A. System Architecture

The prototype is the serving layer over the artifacts of §III and §IV. The
platform diagrams in §IV-B predate it, so the component table below is
authoritative.

!TABLE Prototype Components and Responsibilities
| Layer | Component | Responsibility | Runs on |
|---|---|---|---|
| Model | `models/adapters/<run_id>/` | Immutable adapters, one per run | Disk |
| Serving | `scripts/serve_demo.py` | Loads base + adapter; HTTP on `127.0.0.1:8000`; scores each output | Presenting laptop |
| Scoring | `lrcs.analysis.codemixing` | CMI, SPF and coverage per response | Same process |
| Interface | Served HTML page | Textarea, one button, M1 vs M2 side by side with measures | Browser, same laptop |

Two design decisions constrain what the demo can claim. The server reads its
**system prompt from the training manifest** and refuses to start if that file
is absent, so the demo cannot drift from what the model was trained on — a
different prompt is a different measurement. And the **adapter served is not the
adapter reported**: the demo serves the MLX laptop run because that is the
adapter on the presenting machine, while the reported M2 is the A100 three-seed
run. They score differently (57.808 vs 51.683 raw chrF++). The page says so, and
**no number from the demo appears anywhere else in this report.**

## B. Deployment

**The prototype is not deployed to the cloud.** It runs on the presenting laptop
and serves to localhost; there is no URL a reader can visit. The server prints
this on startup and the page repeats it. The corresponding Linear issue is
marked Done and is not done, which §VII records.

Exact commands from a clean clone, run 12/07/2026:

!TABLE Prototype Setup and Measured Timings
| Step | Command or measurement | Result |
|---|---|---|
| Environment | `python3 -m venv .venv && .venv/bin/pip install mlx-lm` | — |
| Run | `make demo DEMO_PYTHON=.venv/bin/python` | `http://127.0.0.1:8000` |
| Lower memory | `make demo-light` | M2 only |
| M2 load / M1 load | measured | 4.0 s / 4.6 s |
| **Warm start, both** | measured | **8.6 s** |
| First generation | measured | 6.5 s |
| Subsequent generations | measured | **2.3–4.4 s** |

Three practical notes, each learned by being bitten. The Makefile resolves the
interpreter, but on the test machine it selected a Homebrew Python **without**
`mlx_lm` and the server hung rather than printing its install hint, so the
interpreter is passed explicitly above. The **first generation after startup is
slow** — 6.5 s in isolation, but 58.9 s through the HTTP path with both models
resident — so a throwaway request is sent before any audience sees it. And a
cold dependency install takes minutes, not seconds.

## C. Demonstration Evidence

**Nothing is mocked.** Every output below was generated at request time by a
model loaded from disk: no cache, no canned answers, no fallback string.
Decoding is greedy, and the same input was run twice and returned
**byte-identical** text. Scoring uses the same tagger as §III.

!TABLE Live Prototype Outputs, Measured 12/07/2026
| Input | M1 output (CMI) | M2 output (CMI) |
|---|---|---|
| *Please submit your assignment before Friday.* | *(returned unchanged)* **0.00** | *…assignment Friday **tak**.* **16.67** |
| *I was waiting for the bus but it never came.* | *(returned unchanged)* **0.00** | *…it never **aaya**.* **11.11** |
| *Install the standard and TSC pumps.* | **इनस्टॉल करे स्टैंडर्ड और TSC पप्म्स।** **—** | *(returned unchanged)* **0.00** |
| *Honestly bro that movie was lowkey a trainwreck…* | *(unchanged)* **0.00** | *(unchanged)* **0.00** |
| *Je voudrais reserver une table pour deux personnes.* | *Main a table duhara reserve karna chahti hoon…* **25.0** | *Je voudrais reserver **ek** table **for two persons is din**.* **25.0** |

The demonstrable point is not that M2 produces Hinglish. It is that **M1
frequently does not code-switch at all**, returning the English input unchanged,
while M2 moves the code-mixing measures toward the human references.

**What fails, which is the part worth showing.** Rows 3–5 are inputs outside the
training register, chosen in advance and recorded. All three fail, differently.
On the technical input, **M1 emits Devanagari**, violating FR-1's hard
constraint, and tagger coverage collapses to **0.04** with 22 tokens unresolved
so switch-point fraction returns `None` — the *measurement* fails alongside the
model. On the slangy input both models copy verbatim. On the French input M2
keeps the French, inserts Hindi function words, and scores **CMI 25.0, the
highest of the session**: the measure rewards the worst output on the page. That
is §VI-E's finding reproduced live in a single request.

**Stated plainly, what is not real:** no cloud deployment; the served adapter is
not the reported model; and the tagger is lexicon-driven, so a Hindi word
outside its 323 markers never enters CMI at all.
