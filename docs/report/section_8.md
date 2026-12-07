# 8. Conclusions and the 298B plan

**Author:** Shevkar, Yash · **Date:** 5–6 December 2026 · **Against `main`:** `fa68295`
**Linear:** 298-100 (update of 298-86 part 2)
**Supersedes the dated snapshot in** [`docs/handoff_298B.md`](../handoff_298B.md) for report use;
that file remains the November artifact. State below is this week's.

## 8.1 What 298A actually closed

| Area | State | Proof |
|---|---|---|
| Data pipeline, frozen splits, leakage gate | **Done** | `hinge_split_manifest.json` (byte-identical on re-audit); `reports/data_statistics.json` |
| Warehouse + monitor (298-70) | **Done** | `make demo-298-70` → `out/demo/`; `reports/pipeline_monitor.json` |
| Contamination check + real code-mix batch | **Done** | `reports/contamination/`; 28,559-row batch (not yet fit to train) |
| HinGE reference-count reconciliation | **Done** | `reports/hinge_reference_count.md` — 4,799 is correct |
| Sections 3.5, 4.3; fertility on real HinGE | **Done** | Workbook 2; `reports/fertility.csv` |
| M1 zero-shot + M2 QLoRA on real HinGE (3 seeds) | **Done** | `reports/m1_m2_comparison.md` — raw chrF++ 40.666 → 51.683; chrF++_hi re-score pending for run B |
| Primary metric registration | **Done** | chrF++_hi, 1 Dec 2026 |
| M2 ablation + tokenizer study | **Done** (board title cleanup is Waghmare's) | `results/ablation_*`, `results/tokenizer_study_*` |
| Live prototype (`make demo`) | **Done** for TM2 | `docs/demo_runbook.md`, `scripts/serve_demo.py` |
| Reproducibility audit | **Done, twice** | Nov 9 + Dec 5 (§7) |

**In review / stale open:** draft PR #33 (GPU allocation runbook) — content largely on `main`
via later merges; PR itself still open. **No arm was descoped** (298-72).

## 8.2 What moves to 298B (honest unfinished work)

| Item | Why it is unfinished | First owner |
|---|---|---|
| **M3** vocabulary extension + CPT | On plan: one model in 298A, three in 298B | Waghmare / Savalia |
| **Control A** (CPT, original tokenizer) | Required for attribution; budgeted 20 h, may cost 36 | same |
| **Control B** (continue each M2 seed) | Needs resume-from-adapter in `train_qlora.py` | Waghmare |
| **M4** synthetic / augmented fine-tune | Needs a filter decision on the 28,559-row batch first | Waghmare + Shevkar |
| **mBART baseline** (298-52) | Never run; 15 GPU-h still reserved; MixMT test replaced by CMU DoG | Thomas Lnu |
| **Gold set 0/800** + pilot ratings | Agreement study blocked | Savalia |
| Code-mix filter + human sample check | Gate before M4 trains | Shevkar / Waghmare |
| Remaining Samanantar shards | Only one shard contamination-checked | Shevkar |

## 8.3 Build order and compute (298-72 numbers)

Same frozen benchmark: HinGE splits **3,738 / 468 / 468**, manifest hashes unchanged. Primary
metric: **chrF++_hi**. Decision rule: `DECISION_RULE` in `evaluation/run_eval.py`
(null floor 1.0 or 2× M1 seed std; α = 0.05; success gain ≥ 3.0 with non-overlapping seed bars).

| Order | Arm | GPU-h (plan) | Notes |
|---|---|---|---|
| 0 | Finish / re-score M2 on chrF++_hi; bank adapters | from reserve | Ablation reference arm |
| 1 | **mBART baseline** on CMU DoG | **15** | Harness credibility before new arms |
| 2 | **M3** — one K chosen on CPU/dev, then CPT | **36** | K sweep is tokenizer-only |
| 3 | **Control B** — resume each M2 seed to M3 hours | **11** | Not a from-scratch retrain |
| 4 | **Control A** — CPT without vocab extension | **20** (risk: **36**) | **Do not schedule until first M3 seed is timed.** If step-matched cost is 36, record a cap decision before starting |
| 5 | **M4** — after code-mix filter | **25** | Contaminated pairs already removed from the generator source |
| — | Inference / eval throughout | **20** | |
| | **Plan total** | **154** against **165** cap | **11** h reserve; failed runs count against it |

Funding still follows `docs/COMPUTE_ALLOCATION.md`. Colab A100 / L4 remain the proven fallback.

## 8.4 Prototype → complete application

298A ships a **live local demo** (`make demo` → `scripts/serve_demo.py` on
`http://127.0.0.1:8000`): audience-chosen English input, M1/M2 generations, no GPU required for
the data path. 298B turns that into a small application:

1. **Keep the same inference server**, add a thin browser UI (form → generate → show chrF++_hi
   against a reference when one exists, else show the hypothesis only).
2. **Version the served adapters by run id** (see §8.5); the UI exposes which run is live.
3. **Wire the warehouse monitor** so a nightly pipeline drift alert is visible on a status page
   (`reports/pipeline_monitor.json` already exists).
4. **Do not** expand into multi-user auth or production hosting in 298B — one-machine, one-GPU
   demonstration is the scope.

## 8.5 Retraining design

This did not exist in the repository before this section. It uses pieces we already have:
the leakage gate, the pipeline monitor, `DECISION_RULE`, and run-id'd adapters.

### Trigger

Retrain (or continue-train) when **any** of the following fires:

| Trigger | Signal already in repo | Action |
|---|---|---|
| **Schedule** | Semester milestones below | Planned M3 / Control / M4 runs |
| **Data drift** | `scripts/monitor_pipeline.py` / `pipeline_monitor.json` — stage counts or input SHA change vs the committed baseline | Halt serving of that data revision; re-run pipeline; only retrain if the frozen **test** hash would change (it must not, without an explicit split version bump) |
| **Leakage** | Split leakage gate exit 3 | **No train.** Fix data; never bypass |
| **Metric regression** | New candidate vs current champion under `DECISION_RULE` on chrF++_hi | If verdict is `worse`, do not promote; if `null`, keep champion |
| **Budget** | `common/repro.py --summary runs/` approaching 165 h | Stop new arms; spend reserve only on failed-seed retries |

### Versioning

- Every train/eval writes a run contract: seed, commit, GPU-hours, data SHA, metric name.
- Adapters and hypothesis files live under `results/<run_id>/` (pattern already used by the
  ablation and tokenizer study).
- The **champion** pointer is a small committed JSON (to be added when M3 lands) naming
  `run_id`, metric mean ± std, and the git commit that produced it.

### Evaluation gate (promotion)

A candidate replaces the champion only if **all** hold:

1. Scored with **chrF++_hi** on the frozen HinGE test split (sources required).
2. `verdict(candidate − champion)` is `improvement` under `DECISION_RULE`
   (gain ≥ null threshold, bootstrap CI lower bound > 0, p < 0.05), **or** the arm is a
   first-of-kind baseline with no champion yet.
3. AI-1 success bar against M1, when claiming "success": gain ≥ 3.0 and non-overlapping seed
   error bars (`meets_success_bar`).
4. Run contract complete; GPU-hours logged; no leakage-gate failure on the data revision used.

### Rollback

Adapters are immutable once written under a `run_id`. Rollback is **re-pointing the champion
pointer** (and the demo's loaded adapter path) to the previous `run_id` — not deleting the
failed run. Failed candidates stay on disk for the error-analysis section. If a data SHA
regression is detected, roll back the served data revision the same way: serve the last
manifest whose test hash matches the frozen `hinge_split_manifest.json`.

## 8.6 298B milestones (enter on Linear before the semester)

| Milestone | Target | Exit criterion |
|---|---|---|
| M0 Board + metric hygiene | Week 1 | chrF++_hi on all banked M2 hyps; 298-74 title fixed; gold-set schedule set |
| M1 Baseline credibility | Week 2–3 | mBART (or documented block) on CMU DoG within the revised tolerance |
| M2 M3 + controls | Week 4–8 | M3 one-K trained; Control A scheduled only after M3 timing; Control B resumed |
| M3 M4 + filter | Week 6–10 | Code-mix filter signed; M4 three seeds; ladder under `DECISION_RULE` |
| M4 Product slice | Week 10–12 | UI on `serve_demo`; champion pointer; monitor on status page |
| M5 Report | Week 12–14 | Final ladder table; one clear attribution claim (vocab vs compute vs data) |

Create these as Linear milestones on the 298B team board before classes start; assign M3/M4
issues under them rather than leaving them as undated Backlog.

## 8.7 The one result 298B should be able to report

**Whether vocabulary extension, not just extra compute or extra synthetic data, improves
chrF++_hi on frozen HinGE test.** That is M3 vs M2 vs Control A vs Control B under one decision
rule. Everything else in this plan exists to make that sentence true or false with a citation.

## 8.8 What a new contributor must obtain

| Item | Where | Ask |
|---|---|---|
| HinGE (CC-BY-4.0) | `scripts/fetch_data.py --only hinge` | Shevkar |
| Samanantar / Dakshina shards (if extending M4) | `data/raw/MANIFEST.json` | Shevkar |
| GPU (A100/L4 class) | Colab or allocation in `COMPUTE_ALLOCATION.md` | Singh |
| Linux + CUDA for `requirements.txt` | — | Singh |

## Appendix A — personal contribution (Shevkar, Yash)

In 298A I owned the data layer end to end: re-deriving the source-disjoint HinGE splits and
showing the released HinglishEval splits overlap 78.1% (298-11); the four-stage pipeline as one
command (298-38); the SQLite warehouse, demo queries, and pipeline monitor (298-70); the
Samanantar contamination check that found 13.7% of HinGE test sources in one shard (298-58) and
the real-corpus code-mix batch gated on that check (298-76); the HinGE 4,799 vs 4,803
reconciliation (298-77); the November reproducibility audit and 298B hand-off (298-86) plus this
December re-audit and plan (298-99, 298-100); and Workbook 2 sections 3.1, 3.2, 3.5, and 4.3.
