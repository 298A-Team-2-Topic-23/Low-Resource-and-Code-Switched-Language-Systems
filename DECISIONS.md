# Decision record

Linear **298-60**. Written by Waghmare, Sarvesh, 7 December 2026.

The locked decisions of 298A, as ADRs. Each records what was decided, why, and what it costs. A
decision is changed by adding a new record that supersedes the old one, never by editing the old
one — ADR-002 and ADR-003 are a worked example of exactly that.

---

## ADR-001 — Qwen2.5-7B-Instruct as the base model

**Status:** Accepted, 24 September 2026. **Linear:** 298-24, 298-53.

Open weights, a permissive licence, a tokenizer that already emits Devanagari, and a 4-bit MLX
build that runs on a team laptop, so the demo does not depend on a GPU allocation that had not
arrived. **Cost:** results are specific to one model family; nothing here shows the finding
generalises.

## ADR-002 — chrF++ as the primary metric

**Status:** **Superseded by ADR-003**, 1 December 2026. **Linear:** 298-33.

Character n-grams give partial credit for Romanized spelling variants (`nahi` / `nhi` / `nahin`)
where BLEU's exact word match gives none. Registered in Workbook 1 §1.2 with a +3-point success
criterion.

## ADR-003 — chrF++_hi replaces raw chrF++ as primary

**Status:** Accepted, 1 December 2026. **Linear:** 298-74.
**Record:** `reports/metric_registration_2026-12-01.md`.

The tokenizer study showed the **English source, submitted untouched, scoring 62.15 raw chrF++ —
above every system and above a human translator at 33.90.** Raw chrF++ was ranking English
retention, not translation. chrF++_hi masks source-retained tokens before scoring, so untouched
English scores **0 by construction**.

Registered **with a validity rule committed before any system was scored on it**: the metric is
accepted only if CEILING > SHUFFLE on the anchors. On HinGE that is 24.311 against 9.416, so it
was accepted.

**Cost:** the three reported A100 runs were scored with `--ref`, not `--ref-jsonl`, so they carry
no `chrf++_hi` and the generations were not retained. §6.2 reports that column as empty and
cannot fill it. This is the single most expensive consequence of a late metric change, and it is
stated rather than papered over.

## ADR-004 — The split manifest is frozen, and the leakage gate is never bypassed

**Status:** Accepted, 8 October 2026. **Linear:** 298-11, 298-38.
**Record:** `data/processed/manifests/hinge_split_manifest.json`.

Splits are **source-disjoint** at 3,738 / 468 / 468, seeded at 42, and the manifest carries
SHA-256 and record ids per split. Re-deriving it produces a **byte-identical** file; nightly CI
re-verifies the hashes. The released HinglishEval splits were measured to overlap **78.1%**,
which is why we derive our own.

The leakage gate exits **3** and writes no manifest. **It is never bypassed.** A split version
bump is an explicit, recorded decision, not a side effect of a pipeline run.

## ADR-005 — The decision rule is pre-registered and lives beside the numbers

**Status:** Accepted, 9 November 2026. **Linear:** 298-79.
**Record:** `DECISION_RULE` in `evaluation/run_eval.py`.

Null floor 1.0 chrF++ or 2× the M1 seed standard deviation, whichever is larger; α = 0.05;
paired bootstrap at 1,000 resamples, seed 12345; success gain ≥ 3.0 with non-overlapping seed
error bars. **Written before any arm ran.**

`meets_success_bar` returns `None` at a single seed, so a one-seed arm cannot be awarded a
verdict by accident. This is why §6.3 reports three ablation arms as *unmeasured* rather than
null: "measured once" is not "no effect".

## ADR-006 — QLoRA, rank 32, seven projections, completion-only loss

**Status:** Accepted, 10 November 2026. **Linear:** 298-53, 298-54.
**Record:** `models/train_qlora.py`, `configs/m2_lora_qwen7b.yaml`.

NF4 with double quantisation; LoRA rank 32, alpha 64, on all seven linear projections;
**80,740,352 trainable parameters, 1.06% of the model**; loss masked to the completion so the
prompt is not trained on; cosine schedule, 3% warmup, lr 2e-4, effective batch 32, max length
512, 351 steps per seed; seeds 13 / 42 / 1337.

**Cost, recorded in §6.3:** every full arm's validation loss bottomed at **step 225 of 351**, and
the reported adapters are the step-351 checkpoints. We report a checkpoint we have evidence
against, and a better one we cannot claim because `load_best` missed promotion by 0.022.

## ADR-007 — The compute cap is 165 GPU-hours

**Status:** Accepted, 12 November 2026. **Linear:** 298-72.
**Record:** `docs/COMPUTE_ALLOCATION.md`, §8.3.

177 estimated hours against a 145-hour cap was resolved by re-planning to **154 against a revised
165**, leaving an 11-hour reserve that failed runs count against. No arm was descoped.

**Known defect, recorded in §6.5:** `run_summary.py` books every run as `pre-contract` while the
M1 and M2 arm rows read 0.000 spent against allocations of 2 and 25, so roughly 27 hours of
finished work are double-counted. The attribution is broken; the arithmetic of the cap is not.

## ADR-008 — The prototype is local, and we say so

**Status:** Accepted, 12 November 2026; restated 7 December. **Linear:** 298-56.
**Record:** `scripts/serve_demo.py`, §5.2.

There is no cloud deployment. `make demo` serves `http://127.0.0.1:8000` from the presenting
laptop, and the server prints that 298-56 remains open on startup. Nothing in the demo is mocked:
greedy decoding, no cache, no canned answers, same input twice gives the same output.

**Cost:** ISA demonstration row 5 is satisfied by a laptop demo, not a URL a grader can visit.
Stating that is better than implying a deployment that does not exist.

## ADR-009 — A documented non-reproduction is reported as a result

**Status:** Accepted, 6 December 2026. **Linear:** 298-91, 298-52.
**Record:** §4.6.

The mBART baseline was specified, implemented, tested and never given a GPU. Rather than quietly
drop the row, §4.6 reports **row 3 of Table 2 as unreachable** and shows why: of the 0.226
ROUGE-L between rows 1 and 3, **0.133 is a dictionary that was never published**, and the paper's
human-reference count (2,176) does not match the public release's 1,976 rows.

**Cost:** Workbook 2 §4.4 made the harness's credibility conditional on reproducing a published
number, so §6.2's rows are uninterpreted measurements on the project's own standard.

## ADR-010 — The gold set and the agreement study move to 298B

**Status:** Accepted, 7 December 2026. **Linear:** 298-21, 298-55, 298-80.
**Record:** §7, §8.2, `reports/audit/board_reconciliation_2026-12-07.md`.

`data/goldtestset/gold_set.csv` holds a header row and **0 of 800 items**. The schema, annotation
guidelines and validator exist; the content does not.

**Cost, and it is the largest one in this file:** the project's headline success criterion —
+3 chrF++ over the zero-shot baseline — is **defined on this set**, so it cannot be evaluated at
all in 298A. §6.2 reports measurements, not a verdict against the criterion.

## ADR-011 — The submission is assembled by a program that can refuse

**Status:** Accepted, 6 December 2026. **Linear:** 298-89.
**Record:** `scripts/build_final_report.py`, `docs/report/ASSEMBLY.md`.

One command assembles the report from the Markdown sources. `--final` **refuses to write a
submission copy** while any section is missing, any Appendix A paragraph is absent, or any
`[PENDING]` marker is live.

The manifest is also the honest status report: a section the board calls Done but the manifest
reports as `NOT ON MAIN` is not done. That check is what caught five falsely-closed issues on
7 December.
