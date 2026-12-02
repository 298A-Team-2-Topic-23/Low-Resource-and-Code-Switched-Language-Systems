#!/usr/bin/env python3
"""
Build notebooks/m2_ablation_study.ipynb -- the controlled ablation of M2.  [298-74]

Generated rather than hand-edited, for the same reason the tokenizer study is: a
notebook nobody can regenerate drifts away from the repository it claims to run,
and a diff of a hand-edited .ipynb is unreviewable. Every code cell is ast.parsed
at build time, so a syntax error fails this script instead of failing in Colab
forty minutes into a GPU session.

    python3 scripts/build_ablation_notebook.py
    -> notebooks/m2_ablation_study.ipynb

What the notebook does, in one line: trains seven single-variable variants of the
committed M2 recipe, scores every one on the full metric suite with a paired
bootstrap against the reference arm, and promotes only the arms whose effect
clears a threshold written to disk before any arm ran.
"""

import argparse
import ast
import json
import pathlib
import sys

REPO_ROOT = pathlib.Path(__file__).resolve().parent.parent
BRANCH = "main"
REPO = "https://github.com/298A-Team-2-Topic-23/Low-Resource-and-Code-Switched-Language-Systems.git"

# Frozen from the committed three-seed M2 runs in results/results.jsonl, read on
# 27 November 2026 before any ablation arm existed. The promotion threshold below
# is derived from this number and from the decision rule registered on
# 11 November (298-79), not chosen to suit a result.
M2_CHRF_MEAN = 51.683
M2_CHRF_STD = 1.154
# The primary metric changed on 2026-12-01 (reports/metric_registration_2026-12-01.md):
# raw chrF++ ranked English retention on this corpus, with untouched English at 62.15
# and the committed M2 at 51.683 -- below the do-nothing floor. The two figures above
# are kept because they are the control's measured spread on the OLD metric, and the
# tests pin them; no spread exists yet on the new one, so promotion falls back to the
# rule's own floor and the verdict threshold is re-derived from the reference arm.
PRIMARY = "chrf++_hi"
METRIC_REGISTERED = "2026-12-01"
M2_CMI_3EP = 24.78      # reports/m1_m2_comparison.md, run B
M2_CMI_016EP = 11.88    # reports/m1_m2_comparison.md, run A (different framework)
HUMAN_CMI = 25.86

cells = []


def md(text):
    cells.append({"cell_type": "markdown", "metadata": {},
                  "source": text.strip("\n").splitlines(keepends=True)})


def code(text):
    body = text.strip("\n")
    if not any(l.lstrip().startswith(("!", "%")) for l in body.splitlines()):
        ast.parse(body)          # fail the build, not the GPU session
    cells.append({"cell_type": "code", "metadata": {}, "execution_count": None,
                  "outputs": [], "source": body.splitlines(keepends=True)})


# =============================================================== 0. framing
md(f"""
# What in M2 actually did the work?

### A controlled ablation of the QLoRA recipe, with a pre-registered promotion rule

**Linear 298-74.** Runtime -> Change runtime type -> **A100** (40 GB). It will run on an
L4 or a T4 at reduced batch size; the arms stay comparable because the batch size is
held fixed across every arm in a session, and the session records which one it used.

---

## Why this notebook exists

Workbook 2 reports one trained model. M2 beats M1 by **{M2_CHRF_MEAN - 40.666:+.3f} chrF++**
over three seeds with non-overlapping intervals, and it lands on the human code-mixing
target. That is a result. It is not yet an *explanation*, because nothing in it says
**which part of the recipe earned the gain**.

One more thing has changed since that number was written, and it comes first. On
2026-12-01 the tokenizer root-cause study measured the do-nothing floor on this test set:
the English source submitted unchanged scores **62.15 raw chrF++**, above M2's
{M2_CHRF_MEAN}, above every zero-shot backbone, and 28 points above a human translator.
Raw chrF++ on HinGE ranks English retention. The primary metric is now **chrF++_hi** --
chrF++ over what the system had to produce, with retained English masked out -- registered
in `reports/metric_registration_2026-12-01.md` and computed by the same harness. Every
arm here is promoted and judged on it; raw chrF++ is still in every table, beside its
floor, so the old numbers can be read against the new.

Scored on chrF++_hi the same day (`results/results.jsonl`): the metric's validity rule
accepts it on HinGE (CEILING 24.31 against a SHUFFLE of 9.42); Llama-3.1-8B zero-shot
22.21, Qwen2.5-7B zero-shot 13.32, and the one M2 generation file in the repository --
run A, the MLX it500 short run -- **8.15, below the shuffle**: it retains 76% of the
English and decorates it with Hindi function words. The three-epoch reference recipe has
never been scored on the primary, because its generations were not kept. **The reference
arm's stage-1 score is the first measurement of where this recipe stands on the metric it
is now judged by**, and the epochs curve is the first controlled test of whether the raw
chrF++ drop from run A to run B was the retention artefact.

The recipe has at least six choices in it, each of which was defended in §4.1 by argument
rather than by measurement:

| Choice | §4.1 says | Measured? |
|---|---|---|
| adapter on all seven projections, not just attention | "attention-only underperforms on generation" | **no** |
| rank 32 | "enough capacity for a 4k-pair corpus" | **no** |
| loss masked to the completion | "otherwise it learns to reproduce the instruction" | **no** |
| three epochs | "one epoch undertrains" | **partly, and confounded** |
| last checkpoint | nothing -- it was the only checkpoint | **no** |

An ablation is the instrument that turns each of those rows from an assertion into a
number. This notebook runs it.

## The one that matters most

`reports/m1_m2_comparison.md` carries the project's strongest finding -- that M2's chrF++
*drop* between a short run and a long one is the price of learning to actually
code-switch -- and then says this about it, in writing:

> Runs A and B differ in quantisation, inference precision and framework as well as in
> training length, so the drop is *consistent with* the mechanism, not a controlled
> demonstration of it. Isolating length alone would need run B's recipe at 0.16 epochs,
> **which has not been done**.

Arms 2 and 3 do it. Same recipe, same quantisation, same framework, same seed, same
decoding -- only the number of epochs moves, at **0.16, 1 and 3**. That is three points on
one curve, and it is the difference between a correlation we noticed and a mechanism we
demonstrated.
""")

md(f"""
## What it costs, honestly

Measured from the committed A100 records: **0.43 GPU-hours per 3-epoch seed** and 0.035
for generation. Validation adds roughly 0.05 per arm, which the committed runs did not pay
because they had no validation. Call it **0.50 per full-length arm-seed**.

| | Runs | GPU-hours |
|---|---:|---:|
| Stage 1 -- seven arms, one seed each | 7 | **~2.9** |
| Stage 2 -- promoted arms plus the control, two more seeds each | 2 to 14 | 1.0 to 7.0 |
| **Total** | 9 to 21 | **3.9 to 9.9**, ~6.9 if three arms promote |

Two of the seven arms are much cheaper than the rest: `epochs_016` is about 19 optimiser
steps (~0.05 GPU-h) and `epochs_1` is 117 (~0.20). The other five carry nearly all the cost.

**Stage 2 is capped.** The pre-registration sets a soft budget, and the stage-2 cell
refuses to start if its own estimate exceeds it -- `OVERRIDE_BUDGET = True` is the explicit
way past, and it is deliberately a thing you have to type. A cell that can spend seven
GPU-hours should not do it while you are getting coffee.

Against a 165 GPU-hour allocation. The notebook prints the project total from `runs/`
at the end rather than quoting a figure here that would go stale.

**Stage 2 exists because three seeds times seven arms is 9 GPU-hours to learn that four of
the arms did nothing.** Stage 1 runs every arm once; only arms whose effect clears the
promotion threshold get the other two seeds. The threshold is written to disk before
stage 1 starts, so the gate cannot be moved afterwards to admit a result somebody liked.

## What this notebook does not establish

Stated here, at the top, rather than in a footnote at the end:

- **One seed is not a measurement.** A stage-1 arm that does not promote is reported as
  *not shown to matter at one seed* -- never as "no effect". The two are different claims
  and the table says which one it is making.
- **These are main effects, not interactions.** Every arm changes one thing from the
  reference. Whether rank 8 would have been fine *if* the adapter also covered the MLP
  projections is not asked here, and a full factorial over six factors is 64 runs.
- **It is one corpus, one base model, 197 test sources.** Nothing here generalises to
  another language pair or another backbone, and §7 says so.
- **`rank8` holds alpha/r fixed at 2** (r32/a64 -> r8/a16). Keeping alpha at 64 would have
  changed the capacity *and* the update scaling, which is two variables. So this arm
  measures capacity at constant scaling, not "rank 8 with everything else identical".
""")

# =============================================================== 1. pre-flight
md("""
---
# 1. Pre-flight

Three things get checked before any download: that there is a GPU, which one it is, and
how much of the budget is already spent. The batch-size profile is chosen **once** here and
held for every arm in the session, because an ablation whose batch size moves between arms
is not an ablation.
""")

code('''
import subprocess, sys, os, json, pathlib, time, textwrap

print(subprocess.run(["nvidia-smi", "--query-gpu=name,memory.total,driver_version",
                      "--format=csv,noheader"],
                     capture_output=True, text=True).stdout.strip() or
      "NO GPU -- Runtime > Change runtime type > GPU, then rerun this cell")
''')

code('''
import torch

assert torch.cuda.is_available(), (
    "no CUDA device. Runtime > Change runtime type > GPU (A100 preferred), then "
    "Runtime > Restart session and run this cell again.")

GPU = torch.cuda.get_device_name(0)
VRAM_GB = torch.cuda.get_device_properties(0).total_memory / 1024**3
BF16 = torch.cuda.is_bf16_supported()

# One profile for the whole session. Effective batch is held at 32 on every card so
# the arms stay comparable; only the split between device batch and accumulation
# moves, which changes memory use and not the optimiser's view of the data.
if VRAM_GB > 30 and BF16:
    PROFILE, BSZ, ACCUM = "a100", 4, 8
elif VRAM_GB > 20:
    PROFILE, BSZ, ACCUM = "l4", 2, 16
else:
    PROFILE, BSZ, ACCUM = "t4", 1, 32

assert BSZ * ACCUM == 32, "effective batch must stay 32 to match the committed M2 runs"

print(f"{GPU}  {VRAM_GB:.1f} GB  bf16={BF16}")
print(f"profile {PROFILE}: device batch {BSZ} x accumulation {ACCUM} = effective 32")
if PROFILE != "a100":
    print("\\nNOT an A100. Arms stay comparable to each other, but wall-clock will be "
          "2-5x the estimates above, and fp16 rather than bf16 changes the numbers "
          "enough that they should not be pooled with the committed A100 results.")
''')

# =========================================================== 1b. persistence
md("""
---
# 1b. Where the work survives to

Stage 1 is about three hours. A hosted Colab runtime does not reliably last three hours,
and `/content` is erased when it goes. Without somewhere durable to write, a disconnect at
hour two costs the whole stage.

So **mount Drive**. Training then writes its checkpoints *straight to Drive* rather than
copying finished adapters afterwards -- copying afterwards only protects a run that
already finished, which is the case that needed no protection. With `--save-steps` set, a
killed arm resumes from its last checkpoint instead of restarting from zero.

Two things are worth knowing before you say yes:

- **Adapters are large and disposable.** Each is about 160 MB, and 21 arm-seeds is roughly
  3.4 GB. An adapter matters only until its generations exist; after that the 20 KB
  hypothesis file is the evidence. `RECLAIM_ADAPTERS = True` deletes each adapter once its
  generations are safely written, which keeps the footprint near 2 GB.
- **Declining is supported.** Set `USE_DRIVE = False` and everything runs in `/content`.
  That is the right choice on a local GPU or a long-lived VM, and the wrong one on a
  hosted Colab runtime.
""")

code('''
USE_DRIVE = True          # False keeps everything in /content
RECLAIM_ADAPTERS = True   # delete each adapter once its generations are written
SAVE_STEPS = 50           # checkpoint cadence, so a killed arm resumes

PERSIST = None
if USE_DRIVE:
    try:
        from google.colab import drive
        drive.mount("/content/drive")
        PERSIST = pathlib.Path("/content/drive/MyDrive/lrcs-ablation")
        PERSIST.mkdir(parents=True, exist_ok=True)
        print("persisting to", PERSIST)
    except Exception as exc:
        # Not fatal, but the consequence has to be stated rather than discovered at
        # hour two of three.
        print("Drive not mounted:", exc)
        print("\\nContinuing in /content. Nothing survives a runtime restart, so if this "
              "is a hosted Colab runtime, fix the mount before starting stage 1.")
else:
    print("USE_DRIVE is False: everything stays in /content and dies with the runtime.")
''')

# =============================================================== 2. repo
md("""
---
# 2. The repository, at a known commit

The notebook runs the committed scripts. It does not reimplement training or scoring,
because a notebook that reimplements the pipeline is measuring the notebook.
""")

code(f'''
REPO = "{REPO}"
BRANCH = "{BRANCH}"
ROOT = pathlib.Path("/content/lrcs")

if ROOT.exists():
    import shutil; shutil.rmtree(ROOT)      # a stale clone is silently the wrong branch
subprocess.run(["git", "clone", "--depth", "1", "--branch", BRANCH, REPO, str(ROOT)],
               check=True)
os.chdir(ROOT)
sys.path.insert(0, str(ROOT))

HEAD = subprocess.run(["git", "rev-parse", "HEAD"], capture_output=True,
                      text=True).stdout.strip()
print("cwd", os.getcwd(), "| branch", BRANCH, "| HEAD", HEAD[:12])

# Fail here, with a readable list, rather than two cells later on "no such file".
need = ["models/train_qlora.py", "models/generate_zeroshot.py", "evaluation/run_eval.py",
        "scripts/build_sft_data.py", "scripts/fetch_data.py", "scripts/run_pipeline.py",
        "scripts/score_codemixing.py", "common/repro.py"]
missing = [f for f in need if not pathlib.Path(f).exists()]
assert not missing, "this branch is missing: " + ", ".join(missing)

# The two flags the whole ablation depends on. If they are absent, the clone predates
# the commit that added them and every arm would silently run the reference recipe --
# seven identical runs reported as an ablation, which is the worst failure available.
help_text = subprocess.run([sys.executable, "models/train_qlora.py", "--help"],
                           capture_output=True, text=True).stdout
for flag in ("--target-modules", "--loss-on", "--dev", "--eval-steps", "--load-best", "--arm"):
    assert flag in help_text, (
        f"{{flag}} is not in this train_qlora.py. Without it the arms are not distinct. "
        "Pull the commit that added it before running anything else.")
print("all seven arms are expressible on this commit")
''')

code('''
# sentencepiece is >=0.2.1, not ==0.2.0, and the reason is worth recording: 0.2.0's
# newest wheel is cp312. Colab has since moved to Python 3.13, so pip found no wheel,
# fell back to building from source, and died for want of a C++ toolchain. 0.2.1
# onwards ships cp39 through cp315.
%pip install -q "transformers==4.57.6" "peft==0.17.1" "bitsandbytes>=0.47" "accelerate==1.10.1" "sentencepiece>=0.2.1" "sacrebleu==2.6.0" datasets protobuf matplotlib

import transformers
print("transformers", transformers.__version__)
assert transformers.__version__.startswith("4."), (
    f"transformers {transformers.__version__} is loaded but 4.x is required.\\n"
    "Runtime -> Restart session, then run from the top. A pip install cannot replace a "
    "module this session has already imported.")
''')

code('''
import importlib.metadata as md_
for pkg in ("torch", "transformers", "peft", "bitsandbytes", "accelerate", "sacrebleu"):
    try:
        print(f"{pkg:<14} {md_.version(pkg)}")
    except md_.PackageNotFoundError:
        print(f"{pkg:<14} MISSING")
''')

# =============================================================== 3. data
md("""
---
# 3. Data

The same four-stage pipeline, the same frozen split manifest. `build_sft_data.py` refuses
to build from a split the leakage gate never cleared, and verifies record counts and ids
against the committed manifest -- so if this cell passes, the arms are training on exactly
the 3,738 pairs §3.6 describes.
""")

code('''
def sh(cmd, **kw):
    """Run a command, stream it, return the exit code."""
    print("$", " ".join(str(c) for c in cmd))
    return subprocess.run([str(c) for c in cmd], **kw).returncode

assert sh([sys.executable, "scripts/fetch_data.py", "--only", "hinge"]) == 0
import shutil as _sh
_sh.copy("data/raw/hinge/HinGE.csv", "data/raw/hinge.csv")

# validate_raw reads data/raw/hinge/HinGE.csv itself and selects the corpus with --only;
# it has had no --input flag since bd25d12. The Colab notebook makes the same call.
assert sh([sys.executable, "scripts/validate_raw.py", "--only", "hinge"]) == 0
assert sh([sys.executable, "scripts/run_pipeline.py",
           "--input", "data/raw/hinge.csv", "--seed", 42]) == 0
assert sh([sys.executable, "scripts/build_sft_data.py"]) == 0
''')

code('''
# The split hashes must match the committed manifest, or every number below describes
# a corpus nobody else has.
committed = json.load(open("data/processed/manifests/hinge_split_manifest.json"))
for s in ("train", "dev", "test"):
    print(f"{s:<6}{committed['splits'][s]['records']:>6}  {committed['splits'][s]['sha256'][:16]}")

TRAIN_TSV, DEV_TSV = "data/processed/hinge/train.tsv", "data/processed/hinge/dev.tsv"
REFS_JSONL = "data/sft/hinge/test_references.jsonl"
for f in (TRAIN_TSV, DEV_TSV, REFS_JSONL):
    assert pathlib.Path(f).exists(), f

SOURCES = [json.loads(l)["english"] for l in open(REFS_JSONL, encoding="utf-8") if l.strip()]
pathlib.Path("out").mkdir(exist_ok=True)
pathlib.Path("out/test.src.txt").write_text("\\n".join(SOURCES) + "\\n", encoding="utf-8")
print(f"\\n{len(SOURCES)} test sources, scored against all of their references")
''')

# =============================================================== 4. prereg
md(f"""
---
# 4. Pre-registration

**This cell runs before any arm trains, and writes its output to disk.** Everything in it
is a commitment made while the results did not yet exist.

### The metric

**chrF++_hi**, registered {METRIC_REGISTERED} (`PRIMARY_METRIC` in `evaluation/run_eval.py`,
`reports/metric_registration_2026-12-01.md`). Raw chrF++ is computed and shown beside it
in every table, with its floor, but nothing is promoted or judged on it. The metric comes
with its own validity rule -- a human translation of the right sentence must beat a human
translation of the wrong one -- and `run_eval.py` prints the verdict on every scoring run.
If that rule rejects the metric on this corpus, no arm is ranked and the notebook says so.

### The promotion threshold

Not a number chosen for this notebook. The decision rule registered on 11 November
(298-79, §4.4.6, and `DECISION_RULE` in `evaluation/run_eval.py`) says an effect counts
only if it clears

> `max(1.0, 2 x the control's seed standard deviation)`

on the primary metric. The committed three-seed M2 runs measured that spread on the *old*
metric: **{M2_CHRF_STD}** raw chrF++ (`results/results.jsonl`), which gave the threshold
this notebook carried until {METRIC_REGISTERED}, max(1.0, 2 x {M2_CHRF_STD}) =
{max(1.0, 2 * M2_CHRF_STD):.3f}. No seed spread exists on chrF++_hi yet: the other two
committed M2 seeds' generations were not kept, and a spread on a different metric is not
transferable. So the rule's own fallback applies -- `null_threshold(None)`:

> **promotion threshold = 1.0 chrF++_hi** (the rule's floor, no control spread measured)

and the threshold the *verdicts* are judged against is re-derived in section 9, from the
reference arm's three seeds on chrF++_hi, **before any verdict is computed**:

> **verdict threshold = max(1.0, 2 x the reference arm's measured seed std on chrF++_hi)**

A promotion threshold of 1.0 is more permissive than 2.308 was, which can only promote
more arms into stage 2; the stage-2 budget cap below is what bounds that. The 298-79 rule
takes the spread from M1, "never from the rung being judged". Here every arm is a variant
of M2, so there is no M1-equivalent; the control is the reference arm. **That is a
deliberate departure from the letter of 298-79 and it is recorded as one**, here and in
the written report, as is the fallback to the floor.

### What promotion means

An arm whose absolute chrF++_hi difference from the reference is at least 1.0 at one seed
gets two more seeds in stage 2. Promotion is about **spending GPU where it can buy
significance** -- it is not itself a finding, and the table never reports it as one.

### Pre-registered prediction P1, the epochs curve

`reports/m1_m2_comparison.md` observed raw chrF++ *falling* from a short run to a long one
while CMI rose, and read it as the price of learning to code-switch. The 2026-12-01 study
offers a sharper reading: raw chrF++ fell because the model stopped copying English, and
the metric was paying for the copying. These are different claims and the epochs curve
separates them. Holding everything but epoch count fixed:

- **CMI rises monotonically** with training: CMI(0.16) < CMI(1) < CMI(3)
- **chrF++_hi does not fall**: chrF++_hi(3) >= chrF++_hi(0.16) - the verdict threshold.
  The epochs that buy code-mixing do not cost the quality of the Hindi produced.

**P1 is refuted if** CMI is non-monotonic across the three points, or if chrF++_hi falls
from 0.16 to 3 epochs by more than the verdict threshold -- that would mean longer training
genuinely degrades the produced Hindi, and the comparison report's mechanism was wrong, not
just its metric. Either outcome is reported. Raw chrF++ across the same three points is
reported beside it as a diagnostic: raw falling while chrF++_hi holds is the retention
artefact demonstrated under control.

### Pre-registered prediction P2, the §4.1 assertions

§4.1 asserts attention-only "underperforms on generation". **P2: `attn_only` scores below
the reference on chrF++_hi.** If it scores at or above, §4.1's justification for adapting
all seven projections was wrong, and the extra trainable parameters were not bought by
evidence. That gets written up as a correction, not buried.
""")

code(f'''
PRIMARY = "{PRIMARY}"

PREREG = {{
    "issue": "298-74",
    "registered_before_any_arm_ran": True,
    "primary_metric": PRIMARY,
    "metric_registered": "{METRIC_REGISTERED}",
    "metric_record": "reports/metric_registration_2026-12-01.md",
    "derived_from": {{
        "rule": "evaluation/run_eval.py DECISION_RULE, registered 2026-11-11 (298-79)",
        "control_spread_on_primary": None,
        "why_none": ("the committed three-seed M2 generations for seeds 13 and 1337 were "
                     "not kept, so no seed spread exists on chrf++_hi; a spread on raw "
                     "chrF++ is not transferable to a metric with a different scale"),
        "superseded_chrf_control": {{"metric": "chrf++", "mean": {M2_CHRF_MEAN},
                                    "seed_std": {M2_CHRF_STD},
                                    "threshold_it_gave": round(max(1.0, 2 * {M2_CHRF_STD}), 3),
                                    "source": "results/results.jsonl, three committed A100 seeds"}},
        "departure_from_298_79": (
            "298-79 takes the seed spread from M1, never from the rung being judged. "
            "Every arm here is an M2 variant, so the control is the reference arm. "
            "Recorded as a departure, as is the fallback to the rule's floor."),
    }},
    "promotion_threshold": 1.0,
    "promotion_threshold_source": "null_threshold(None): the rule's floor, no control spread on the primary",
    "verdict_threshold": (
        "max(1.0, 2 x the reference arm's seed std on chrf++_hi over seeds 42/13/1337), "
        "computed in section 9 after stage 2 and before any verdict"),
    "promotion_means": (
        "an arm clearing the threshold at one seed earns two more seeds. Promotion is a "
        "budget decision, not a finding. A non-promoted arm is reported as 'not shown to "
        "matter at one seed', never as 'no effect'."),
    "stage2_seeds": [13, 1337],
    "stage1_seed": 42,
    "stage2_budget_gpu_h": 5.0,
    "stage2_budget_note": (
        "a soft cap on stage 2 only. Exceeding it does not change the threshold or drop "
        "an arm from the table -- it stops the cell and asks, so that spending seven "
        "GPU-hours is a decision somebody made rather than one that happened."),
    "gpu_h_per_full_arm_seed": 0.50,
    "bootstrap": {{"samples": 1000, "seed": 12345}},
    "predictions": {{
        "P1_epochs_curve": {{
            "claim": ("CMI(0.16) < CMI(1) < CMI(3) and "
                      "chrf++_hi(3) >= chrf++_hi(0.16) - verdict threshold"),
            "because": ("reports/m1_m2_comparison.md attributed the raw chrF++ drop to the "
                        "model learning to restructure into Hindi; the 2026-12-01 study "
                        "says raw chrF++ was paying for copied English, so the drop should "
                        "vanish on the produced material"),
            "refuted_if": ("CMI is non-monotonic across the three epoch points, or "
                           "chrf++_hi falls from 0.16 to 3 epochs by more than the verdict "
                           "threshold"),
            "diagnostic": "raw chrf++ across the same points, reported, not judged",
            "prior_uncontrolled_observation": {{"cmi_016ep": {M2_CMI_016EP},
                                               "cmi_3ep": {M2_CMI_3EP},
                                               "human_cmi": {HUMAN_CMI},
                                               "raw_chrf_016ep": 57.808,
                                               "raw_chrf_3ep": {M2_CHRF_MEAN},
                                               "chrf_hi_016ep_runA": 8.147,
                                               "chrf_hi_shuffle_anchor": 9.416,
                                               "chrf_hi_3ep": None,
                                               "caveat": "those two runs differed in "
                                                         "framework and quantisation too"}},
        }},
        "P2_attention_only": {{
            "claim": "attn_only scores below the reference on chrf++_hi",
            "because": "section 4.1 asserts attention-only underperforms on generation",
            "refuted_if": "attn_only scores at or above the reference",
        }},
    }},
}}

pathlib.Path("out").mkdir(exist_ok=True)
pathlib.Path("out/ablation_preregistration.json").write_text(
    json.dumps(PREREG, indent=2), encoding="utf-8")
THRESHOLD = PREREG["promotion_threshold"]
print(json.dumps(PREREG, indent=2))
print(f"\\npromotion threshold frozen at {{THRESHOLD}} {{PRIMARY}} before any arm ran")
''')

# =============================================================== 5. arms
md("""
---
# 5. The seven arms

Every arm is **one change** from the reference. The reference is the committed M2 recipe:
Qwen2.5-7B-Instruct, NF4 double quantisation, rank 32, alpha 64, dropout 0.05, lr 2e-4,
three epochs, effective batch 32, max length 512, adapter on all seven linear projections,
loss masked to the completion, last checkpoint.

| Arm | What moves | The question it answers |
|---|---|---|
| `reference` | nothing | the control everything is measured against |
| `epochs_016` | 3 -> 0.16 epochs | **closes the named caveat**: is the chrF++/CMI trade-off caused by training length alone? |
| `epochs_1` | 3 -> 1 epoch | the midpoint of that curve; is the move monotonic? |
| `attn_only` | 7 projections -> 4 | was adapting the MLP projections worth the parameters? |
| `rank8` | r32/a64 -> r8/a16 | does 4k pairs need rank 32, at constant alpha/r? |
| `loss_full` | completion-only -> full-sequence loss | what does the common SFT default cost? |
| `load_best` | last -> best-validation checkpoint | was shipping the last checkpoint a mistake? |

Every arm records validation loss, so each one produces a learning curve for slide 6 of
Template 9 -- which the committed M2 run cannot, because it recorded only `train_loss` as
a single scalar.

`load_best` is a separate arm rather than something switched on everywhere, so that the
reference stays **exactly** the committed recipe. If `--load-best` were on for all arms,
the reference would no longer be the run whose seed spread set the threshold, and the
threshold would be measuring one recipe while gating another.
""")

code('''
# eval_steps is per-arm because a 0.16-epoch arm runs ~19 optimiser steps; evaluating
# every 25 would evaluate it zero times and produce no curve at all.
STEPS_3EP = 351          # the committed M2 step count at effective batch 32

ARMS = {
    "reference":  {"flags": {},                                    "eval_steps": 25},
    "epochs_016": {"flags": {"--epochs": 0.16},                    "eval_steps": 3},
    "epochs_1":   {"flags": {"--epochs": 1},                       "eval_steps": 10},
    "attn_only":  {"flags": {"--target-modules": "attention"},     "eval_steps": 25},
    "rank8":      {"flags": {"--rank": 8, "--alpha": 16},          "eval_steps": 25},
    "loss_full":  {"flags": {"--loss-on": "full"},                 "eval_steps": 25},
    "load_best":  {"flags": {"--load-best": None},                 "eval_steps": 25},
}

# A typo in a flag name would be accepted by this dict and then rejected by argparse
# forty minutes in, so check every flag against --help now.
for arm, spec in ARMS.items():
    for flag in spec["flags"]:
        assert flag in help_text, f"{arm}: {flag} is not a train_qlora.py flag"

# And the arms must be distinct, or two rows of the table are the same run.
seen = {}
for arm, spec in ARMS.items():
    key = json.dumps(spec["flags"], sort_keys=True)
    assert key not in seen, f"{arm} and {seen[key]} are the same configuration"
    seen[key] = arm

print(f"{len(ARMS)} arms, all distinct, all expressible on this commit:\\n")
for arm, spec in ARMS.items():
    desc = " ".join(f"{k}={v}" if v is not None else k
                    for k, v in spec["flags"].items()) or "(the committed recipe)"
    print(f"  {arm:<12} {desc}")
''')

# =============================================================== 6. helpers
md("""
---
# 6. Train, generate, score

Three functions, used identically by both stages. Nothing about an arm's treatment depends
on which stage it is in, which is what makes a stage-2 arm's three seeds poolable with its
stage-1 seed.
""")

code('''
MODEL = "Qwen/Qwen2.5-7B-Instruct"
DEV_LIMIT = 200          # enough for a curve; 468 would spend GPU on decimal places

def adapter_dir(arm, seed):
    return pathlib.Path(f"out/abl-{arm}-s{seed}")

def hyp_path(arm, seed):
    """On Drive when mounted, so a dropped runtime keeps every finished generation and
    generate_arm skips it on the next session."""
    name = f"abl.{arm}.s{seed}.txt"
    if PERSIST:
        (PERSIST / "hyps").mkdir(parents=True, exist_ok=True)
        return PERSIST / "hyps" / name
    return pathlib.Path("out") / name

import shutil

# The evidence, as opposed to the adapters: small, irreplaceable, and written to the
# clone in /content, which dies with the runtime. bank() mirrors each file to Drive as
# soon as it is written; restore() brings a prior session's copies back into a fresh
# clone, so the scoring and report cells see them.
EVIDENCE = (("results", "ablation.jsonl"),
            ("runs", "*m2-ablation*.json"),
            ("out", "ablation_preregistration.json"),
            ("out", "codemix_*.json"),
            ("out/curves", "*.loss_curve.json"))

def bank(path):
    """Copy one evidence file to the same relative path under PERSIST."""
    path = pathlib.Path(path)
    if PERSIST and path.exists():
        dest = PERSIST / path
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(path, dest)

def bank_all():
    for folder, pattern in EVIDENCE:
        for f in pathlib.Path(folder).glob(pattern):
            bank(f)

def restore():
    """Copy evidence banked by an earlier session back into this clone."""
    if not PERSIST:
        return 0
    restored = 0
    for folder, pattern in EVIDENCE:
        for f in (PERSIST / folder).glob(pattern):
            dest = pathlib.Path(folder) / f.name
            dest.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(f, dest)
            restored += 1
    return restored

def curve_path(arm, seed):
    return pathlib.Path("out/curves") / f"{arm}.s{seed}.loss_curve.json"

def save_curve(arm, seed):
    """Keep loss_curve.json outside the adapter directory, which reclaim() deletes."""
    for d in (persist_dir(arm, seed), adapter_dir(arm, seed)):
        src = d / "loss_curve.json"
        if src.exists():
            dest = curve_path(arm, seed)
            dest.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(src, dest)
            bank(dest)
            return dest
    return None

def persist_dir(arm, seed):
    """Where training actually writes. On Drive when mounted, so a killed runtime
    leaves its checkpoints behind rather than taking them with it."""
    local = adapter_dir(arm, seed)
    return (PERSIST / local.name) if PERSIST else local

def train_arm(arm, seed):
    """Train one arm at one seed. Returns the local adapter directory."""
    local, target = adapter_dir(arm, seed), persist_dir(arm, seed)

    if (target / "adapter_config.json").exists():
        if target != local:
            shutil.copytree(target, local, dirs_exist_ok=True)
        print(f"{arm} s{seed}: finished adapter already in {target}, skipping")
        save_curve(arm, seed)
        return local

    ckpts = sorted(target.glob("checkpoint-*"),
                   key=lambda q: int(q.name.split("-")[1])) if target.exists() else []
    if ckpts:
        print(f"{arm} s{seed}: unfinished run found, resuming from {ckpts[-1].name}")

    cmd = [sys.executable, "models/train_qlora.py",
           "--train", TRAIN_TSV, "--src-col", 2, "--tgt-col", 4,
           "--dev", DEV_TSV, "--dev-limit", DEV_LIMIT,
           "--eval-steps", ARMS[arm]["eval_steps"],
           "--out", target, "--model", MODEL, "--seed", seed,
           "--batch-size", BSZ, "--grad-accum", ACCUM,
           "--save-steps", SAVE_STEPS, "--resume",
           "--arm", arm]
    for flag, value in ARMS[arm]["flags"].items():
        cmd.append(flag)
        if value is not None:
            cmd.append(value)
    t0 = time.time()
    rc = sh(cmd)
    assert rc == 0 and (target / "adapter_config.json").exists(), (
        f"{arm} s{seed} failed. runs/*m2-ablation-{arm}* holds the record, including the "
        "exception. Do not continue: the next step would score an adapter that was "
        "never written, and an empty hypothesis file scores as a number rather than "
        "as an error.\\n"
        f"Checkpoints, if any, are in {target}; rerunning this arm resumes from the "
        "newest one.")
    if target != local:
        shutil.copytree(target, local, dirs_exist_ok=True)
    print(f"{arm} s{seed} trained in {(time.time() - t0) / 60:.1f} min -> {target}")
    save_curve(arm, seed)
    bank_all()          # the run record under runs/ was written by train_qlora.py
    return local

def reclaim(arm, seed):
    """Delete an adapter once its generations exist.

    An adapter is 160 MB and is needed only until it has produced its 20 KB of
    generations. Keeping all 21 would be 3.4 GB of Drive for files nothing reads
    again. The guard is deliberate: this refuses to delete anything until the
    hypothesis file is present and the right length."""
    if not RECLAIM_ADAPTERS or not PERSIST:
        return
    h = hyp_path(arm, seed)
    if not (h.exists() and len(h.read_text(encoding="utf-8").splitlines()) == len(SOURCES)):
        print(f"{arm} s{seed}: generations incomplete, keeping the adapter")
        return
    save_curve(arm, seed)      # loss_curve.json lives inside the directory removed below
    for d in (persist_dir(arm, seed), adapter_dir(arm, seed)):
        if d.exists():
            shutil.rmtree(d, ignore_errors=True)
    print(f"{arm} s{seed}: adapter reclaimed, generations and loss curve kept")

def generate_arm(arm, seed):
    """Greedy generation for one arm, identical decoding for every arm."""
    out = hyp_path(arm, seed)
    if out.exists() and out.read_text(encoding="utf-8").strip():
        print(f"{arm} s{seed}: generations already present, skipping")
        return out
    rc = sh([sys.executable, "models/generate_zeroshot.py",
             "--src", "out/test.src.txt", "--out", out, "--model", MODEL,
             "--adapter", adapter_dir(arm, seed), "--seed", seed,
             "--batch-size", 8 if PROFILE == "a100" else 4])
    assert rc == 0, f"generation failed for {arm} s{seed}"
    lines = out.read_text(encoding="utf-8").splitlines()
    assert len(lines) == len(SOURCES), (
        f"{arm} s{seed}: {len(lines)} generations for {len(SOURCES)} sources. "
        "Scoring misaligned files produces a number, not an error, so this stops here.")
    return out
''')

code('''
def score_arm(arm, seeds, vs="reference"):
    """Full metric suite for one arm, with a paired bootstrap against `vs`.

    Scoring goes through evaluation/run_eval.py rather than calling sacrebleu here,
    so the ablation and section 4.4 are scored by the same code: multi-reference
    chrF++, the spelling-normalised variant, BLEU, ROUGE-L, WER and TER.
    """
    hyps = [str(hyp_path(arm, s)) for s in seeds]
    cmd = [sys.executable, "evaluation/run_eval.py",
           "--hyp", *hyps, "--ref-jsonl", REFS_JSONL,
           "--system", f"ablation:{arm}",
           "--out", "results/ablation.jsonl", "--bootstrap", 1000]
    if vs and arm != vs:
        cmd += ["--vs-hyp", *[str(hyp_path(vs, s)) for s in seeds],
                "--vs-system", f"ablation:{vs}"]
    assert sh(cmd) == 0, f"scoring failed for {arm}"
    bank("results/ablation.jsonl")
    rows = [json.loads(l) for l in open("results/ablation.jsonl", encoding="utf-8")
            if l.strip()]
    return [r for r in rows if r["system"] == f"ablation:{arm}"][-1]

def codemix_arm(arm, seeds):
    """CMI, switch-point fraction, M-index and burstiness for one arm.

    P1 is a prediction about CMI, so this is not optional telemetry.
    """
    out = f"out/codemix_{arm}.json"
    specs = []
    for s in seeds:
        specs += ["--hyp", f"{arm}_s{s}={hyp_path(arm, s)}"]
    assert sh([sys.executable, "scripts/score_codemixing.py",
               "--sources", REFS_JSONL, *specs, "--out", out]) == 0
    bank(out)
    return json.load(open(out))

print(f"restored {restore()} evidence files from an earlier session" if PERSIST else
      "no Drive: nothing to restore, and nothing will survive the runtime")
''')

# =============================================================== 7. stage 1
md("""
---
# 7. Stage 1 -- every arm, one seed

Seed 42, the middle of the committed three. About 2.5 GPU-hours on an A100.

Arms run **shortest first**. If the session dies, the cheap arms are already banked, and
`epochs_016` -- the one that closes the caveat the comparison report names -- is banked
first of all.
""")

code('''
STAGE1_SEED = PREREG["stage1_seed"]

# Shortest first: a lost session should cost the longest arm, not the most important one.
ORDER = ["epochs_016", "epochs_1", "rank8", "attn_only", "reference", "load_best", "loss_full"]
assert set(ORDER) == set(ARMS), "the run order must cover every arm exactly once"

stage1 = {}
for arm in ORDER:
    print(f"\\n{'=' * 70}\\n{arm}  (seed {STAGE1_SEED})\\n{'=' * 70}")
    train_arm(arm, STAGE1_SEED)
    generate_arm(arm, STAGE1_SEED)
    reclaim(arm, STAGE1_SEED)      # only after the generations are verified complete
    stage1[arm] = "trained"
    print(f"banked: {sorted(stage1)}")
''')

code('''
# Scoring is CPU work and costs no GPU time, so it happens after every arm is trained
# rather than between arms -- a session that dies mid-stage loses no generations.
S1 = {}
for arm in ORDER:
    S1[arm] = score_arm(arm, [STAGE1_SEED])
CM1 = {arm: codemix_arm(arm, [STAGE1_SEED]) for arm in ORDER}

assert PRIMARY in S1["reference"]["metrics"], (
    f"run_eval.py did not report {PRIMARY}: the checkout predates the 2026-12-01 metric "
    "registration, or scoring ran without --ref-jsonl")
ref_primary = S1["reference"]["metrics"][PRIMARY]["mean"]
ref_chrf = S1["reference"]["metrics"]["chrf++"]["mean"]
print(f"\\nreference {PRIMARY} at one seed: {ref_primary:.3f}")
print(f"reference raw chrF++ at one seed: {ref_chrf:.3f}")
old = PREREG["derived_from"]["superseded_chrf_control"]
print(f"committed three-seed M2, raw:     {old['mean']} +/- {old['seed_std']}")
print("\\nThe raw figures should sit within about one standard deviation of each other. If "
      "\\nthey do not, this session differs from the committed runs in something unrecorded, "
      "\\nand that has to be chased before the arms mean anything.")

# The metric's own validity rule, applied to this session's references by run_eval.
V = (S1["reference"].get("anchors") or {}).get("validity")
assert V, "run_eval.py recorded no validity verdict: the references have no multi-reference subset"
print(f"\\n{PRIMARY} validity on this corpus: CEILING {V['ceiling']:.3f} vs SHUFFLE "
      f"{V['shuffle']:.3f} -> {'ACCEPTED' if V['accepted'] else 'REJECTED'}")
assert V["accepted"], (
    f"{PRIMARY} is REJECTED by its registered validity rule on this corpus: a human "
    "translation of the right sentence does not beat one of the wrong sentence. No arm is "
    "ranked on it. Report the rejection; do not promote or judge.")
''')

# =============================================================== 8. gate
md("""
---
# 8. The gate

The threshold was frozen in section 4. This cell only applies it.
""")

code('''
# score_codemixing.py writes a flat dict keyed by system name, and adds two rows of
# its own: the human references (the target) and the English sources (the floor, CMI 0).
# Those two come free and are what make an arm's CMI readable rather than just a number.
HUMAN_KEY = "human references (target)"

# Two levels: CM1/CMF are keyed by arm, and each arm's file is keyed by "<arm>_s<seed>".
# Both indexes are asserted, because a wrong key here reads as a missing metric rather
# than as a mistake.
def cm_of(cmall, arm, seed, field="cmi_mean_all"):
    assert arm in cmall, f"no code-mixing file for arm {arm}: have {sorted(cmall)}"
    block, key = cmall[arm], f"{arm}_s{seed}"
    assert key in block, f"{key} not in {sorted(block)}"
    return block[key][field]

def cmi_of(cmall, arm, seed):
    return cm_of(cmall, arm, seed, "cmi_mean_all")

def cm_mean(cmall, arm, seeds, field="cmi_mean_all"):
    """Mean of a code-mixing field across an arm's seeds."""
    vals = [cm_of(cmall, arm, s, field) for s in seeds]
    return sum(vals) / len(vals)

def human_cm(cmall, field="cmi_mean_all"):
    """The human reference target, present in every arm's file."""
    return next(iter(cmall.values()))[HUMAN_KEY][field]

rows, promoted = [], []
for arm in ARMS:
    score = S1[arm]["metrics"][PRIMARY]["mean"]
    delta = score - ref_primary
    clears = abs(delta) >= THRESHOLD and arm != "reference"
    rows.append({"arm": arm, "primary": round(score, 3), "delta": round(delta, 3),
                 "chrf_raw": round(S1[arm]["metrics"]["chrf++"]["mean"], 3),
                 "cmi": round(cmi_of(CM1, arm, STAGE1_SEED), 2),
                 "promoted": clears})
    if clears:
        promoted.append(arm)

print(f"{'arm':<12}{PRIMARY:>11}{'delta':>9}{'raw chrF++':>12}{'CMI':>8}   promoted")
print("-" * 64)
for r in rows:
    print(f"{r['arm']:<12}{r['primary']:>11.3f}{r['delta']:>+9.3f}{r['chrf_raw']:>12.3f}"
          f"{r['cmi']:>8.2f}   {'YES' if r['promoted'] else '--'}")
print(f"\\nthreshold {THRESHOLD} {PRIMARY} (the rule's floor, frozen before stage 1)")
print(f"promoted: {promoted or 'none -- no arm moved the primary by 1.0 at one seed'}")
# The pre-registered rate is an A100 prior. The estimate that gates stage 2 uses what
# each arm actually cost at seed 42 on *this* GPU, read from its run record: on the L4
# of 2026-12-02 a full arm-seed cost 1.16 GPU-h against the 0.5 prior, the estimate
# said 4.0, stage 2 cost 5.4 and the soft cap was crossed without the cell asking.
RATE = PREREG["gpu_h_per_full_arm_seed"]

def arm_cost(arm, seed=STAGE1_SEED):
    """GPU-hours this arm cost at `seed` in this session, from its run record; the
    pre-registered prior when the record is missing (a resumed session, say)."""
    recs = sorted(pathlib.Path("runs").glob(f"*_m2-ablation-{arm}_seed{seed}.json"))
    if not recs:
        return RATE
    return json.loads(recs[-1].read_text(encoding="utf-8")).get("gpu_hours") or RATE

MEASURED = {arm: arm_cost(arm) for arm in ARMS}
# The control is always re-run at the other two seeds: without three reference seeds
# there is no error bar for a promoted arm to be compared against.
STAGE2_EST = sum(MEASURED[a] for a in ["reference"] + promoted) * len(PREREG["stage2_seeds"])
print(f"measured at seed {STAGE1_SEED} on {GPU}: "
      + ", ".join(f"{a} {MEASURED[a]:.2f}" for a in ARMS) + " GPU-h "
      f"(pre-registered prior {RATE} per full arm-seed)")
print(f"stage 2 estimate: {len(promoted)} promoted + 1 control, "
      f"x{len(PREREG['stage2_seeds'])} seeds at measured cost = ~{STAGE2_EST:.1f} GPU-h "
      f"(soft budget {PREREG['stage2_budget_gpu_h']})")
''')

md(f"""
### If nothing promotes

That is a result, and a publishable one: it would say the recipe is **robust** to every
choice tested -- that rank 32, the MLP projections and completion-only masking are all
defensible but none of them is load-bearing at this corpus size. §4.4.6 committed to
publishing null results before any result existed, and this is where that commitment
either holds or does not.

It would also sharpen the M3 argument considerably. If none of the *adapter* choices
matter, then the remaining gain has to come from the tokenizer and the data -- which is
exactly what M3 and M4 change, and exactly what the root-cause study measures.
""")

# =============================================================== 9. stage 2
md("""
---
# 9. Stage 2 -- promoted arms, two more seeds

Seeds 13 and 1337, so each promoted arm ends with the same three seeds as the committed M2
runs and the two are directly comparable. The reference arm is promoted unconditionally:
without three reference seeds there is no error bar to compare an arm against.
""")

code('''
STAGE2 = ["reference"] + [a for a in ORDER if a in promoted]
OVERRIDE_BUDGET = False      # set True to spend past the pre-registered soft budget

est = sum(MEASURED[a] for a in STAGE2) * len(PREREG["stage2_seeds"])
print("stage 2:", STAGE2, "at seeds", PREREG["stage2_seeds"])
print(f"estimated {est:.1f} GPU-h at this GPU's measured seed-{STAGE1_SEED} cost, "
      f"against a soft budget of {PREREG['stage2_budget_gpu_h']}")

assert est <= PREREG["stage2_budget_gpu_h"] or OVERRIDE_BUDGET, (
    f"stage 2 would cost about {est:.1f} GPU-h, over the {PREREG['stage2_budget_gpu_h']} "
    f"soft budget registered before stage 1, because {len(promoted)} arms promoted.\\n\\n"
    "Three ways forward, and all three are defensible:\\n"
    "  1. set OVERRIDE_BUDGET = True above and rerun this cell. The allocation is 165 "
    "GPU-hours and the project has spent about 3, so this is affordable; it just has "
    "to be a choice.\\n"
    "  2. drop STAGE2 to the arms with the largest |delta| and say in the report that "
    "the others cleared the threshold but were not re-run, and why.\\n"
    "  3. keep single-seed results for the cheap arms (epochs_016 and epochs_1 are "
    "about 0.05 and 0.20 GPU-h a seed) and spend the budget on the expensive ones.\\n\\n"
    "What is NOT allowed is quietly reporting a promoted arm's single seed as though "
    "it had three. The seeds column is in the table for exactly this reason.")

for arm in STAGE2:
    for seed in PREREG["stage2_seeds"]:
        print(f"\\n{'=' * 70}\\n{arm}  (seed {seed})\\n{'=' * 70}")
        train_arm(arm, seed)
        generate_arm(arm, seed)
        reclaim(arm, seed)
''')

code('''
ALL_SEEDS = [STAGE1_SEED] + PREREG["stage2_seeds"]
FINAL, CMF = {}, {}
for arm in ARMS:
    seeds = ALL_SEEDS if arm in STAGE2 else [STAGE1_SEED]
    FINAL[arm] = score_arm(arm, seeds)
    CMF[arm] = codemix_arm(arm, seeds)
    FINAL[arm]["_seeds"] = seeds
print("scored:", {a: len(FINAL[a]["_seeds"]) for a in FINAL})

# The verdict threshold, as pre-registered in section 4: the rule applied to the
# reference arm's measured spread on the primary, now that three seeds exist. Computed
# here, before any verdict below reads it, and written next to the pre-registration so
# the two numbers sit together on disk.
ref_std = FINAL["reference"]["metrics"][PRIMARY]["std"]
assert ref_std is not None, "the reference arm has one seed: stage 2 did not run it"
THRESHOLD_FINAL = round(max(1.0, 2 * ref_std), 3)
pathlib.Path("out/ablation_verdict_threshold.json").write_text(json.dumps({
    "metric": PRIMARY, "reference_seeds": FINAL["reference"]["_seeds"],
    "reference_mean": FINAL["reference"]["metrics"][PRIMARY]["mean"],
    "reference_seed_std": ref_std, "rule": "max(1.0, 2 * std)",
    "verdict_threshold": THRESHOLD_FINAL,
    "promotion_threshold_was": THRESHOLD}, indent=2), encoding="utf-8")
bank("out/ablation_verdict_threshold.json")
print(f"\\nreference {PRIMARY} over {len(FINAL['reference']['_seeds'])} seeds: "
      f"{FINAL['reference']['metrics'][PRIMARY]['mean']:.3f} +/- {ref_std:.3f}")
print(f"verdict threshold = max(1.0, 2 x {ref_std:.3f}) = {THRESHOLD_FINAL}")
''')

# =============================================================== 10. P1
md(f"""
---
# 10. Prediction P1 -- the epochs curve

The one the comparison report said had not been done. Three points, one recipe, one seed,
one framework, one quantisation. Only epochs moved.
""")

code('''
# Measured on this session's own references by the same tagger that scored the arms,
# rather than carried in as a constant: a target typed into a build script can drift
# away from the corpus it is supposed to describe.
HUMAN_CMI = human_cm(CMF, "cmi_mean_all")

EPOCH_ARMS = [("epochs_016", 0.16), ("epochs_1", 1.0), ("reference", 3.0)]
curve = [{"epochs": e,
          "primary": FINAL[a]["metrics"][PRIMARY]["mean"],
          "chrf": FINAL[a]["metrics"]["chrf++"]["mean"],     # raw, the diagnostic
          "cmi": cm_mean(CMF, a, FINAL[a]["_seeds"]),   # same seeds as the table
          "arm": a} for a, e in EPOCH_ARMS]

print(f"{'epochs':>8}{PRIMARY:>11}{'raw chrF++':>12}{'CMI':>9}")
for p in curve:
    print(f"{p['epochs']:>8}{p['primary']:>11.3f}{p['chrf']:>12.3f}{p['cmi']:>9.2f}")
print(f"{'human':>8}{'--':>11}{'--':>12}{HUMAN_CMI:>9.2f}")

cmis = [p["cmi"] for p in curve]
prims = [p["primary"] for p in curve]
chrfs = [p["chrf"] for p in curve]
cmi_monotonic = cmis[0] < cmis[1] < cmis[2]
primary_holds = prims[2] >= prims[0] - THRESHOLD_FINAL
raw_falls = chrfs[0] > chrfs[2]                      # diagnostic only, not judged
P1 = "SUPPORTED" if (cmi_monotonic and primary_holds) else "REFUTED"

print(f"\\nCMI rises monotonically          : {cmi_monotonic}")
print(f"{PRIMARY} holds 0.16 -> 3 (±{THRESHOLD_FINAL}): {primary_holds}  "
      f"({prims[0]:.3f} -> {prims[2]:.3f})")
print(f"raw chrF++ falls 0.16 -> 3        : {raw_falls}  ({chrfs[0]:.3f} -> {chrfs[2]:.3f}; diagnostic)")
print(f"\\nP1 (pre-registered): {P1}")
if P1 == "SUPPORTED" and raw_falls:
    print("\\nThe epochs that buy code-mixing do not cost the produced Hindi, and raw chrF++\\n"
          "fell anyway: that is the retention artefact demonstrated under control. The\\n"
          "uncontrolled run A / run B comparison in reports/m1_m2_comparison.md is now a\\n"
          "controlled one, and its mechanism survives with its metric corrected.")
elif P1 == "SUPPORTED":
    print("\\nCMI rose and the produced Hindi held. Raw chrF++ did not fall here, so the\\n"
          "earlier drop is attributed to the framework and quantisation change, not length.")
else:
    print("\\nThe trade-off is NOT explained by training length alone. The run A / run B\\n"
          "drop must then owe something to the framework and quantisation change, and\\n"
          "section 4.4's reading of it needs rewriting. Report this as it stands.")
''')

code('''
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(11, 4.2), dpi=150)
xs = [p["epochs"] for p in curve]

ax1.plot(xs, chrfs, "o-", color="#2a5db0", lw=2)
ax1.set_xlabel("epochs"); ax1.set_ylabel("chrF++")
ax1.set_title("Surface agreement falls", fontsize=11)
ax1.grid(alpha=0.25)

ax2.plot(xs, cmis, "o-", color="#b4420f", lw=2, label="M2 arms")
ax2.axhline(HUMAN_CMI, ls="--", color="#5a5a66", lw=1.2,
            label=f"human references ({HUMAN_CMI})")
ax2.set_xlabel("epochs"); ax2.set_ylabel("CMI")
ax2.set_title("Code-mixing rises toward the human target", fontsize=11)
ax2.legend(fontsize=8); ax2.grid(alpha=0.25)

fig.suptitle(f"The epochs curve, one recipe, one seed  —  P1 {P1}", fontsize=12)
fig.tight_layout()
pathlib.Path("reports/figures").mkdir(parents=True, exist_ok=True)
fig.savefig("reports/figures/fig_ablation_epochs_curve.png",
            facecolor="white", bbox_inches="tight")
print("wrote reports/figures/fig_ablation_epochs_curve.png")
plt.show()
''')

# =============================================================== 11. curves
md("""
---
# 11. Learning curves

Template 9's slide 6 asks for them. The committed M2 run cannot produce one: its record
holds `train_loss` as a single scalar. Every arm here writes `loss_curve.json`.
""")

code('''
fig, ax = plt.subplots(figsize=(9, 5), dpi=150)
drawn = 0
for arm in ARMS:
    p = curve_path(arm, STAGE1_SEED)
    if not p.exists():
        print(f"{arm}: no loss_curve.json")
        continue
    hist = json.load(open(p))["log_history"]
    tr = [(e["step"], e["loss"]) for e in hist if "loss" in e]
    ev = [(e["step"], e["eval_loss"]) for e in hist if "eval_loss" in e]
    if tr:
        line, = ax.plot(*zip(*tr), lw=1.4, label=f"{arm} (train)")
        if ev:
            ax.plot(*zip(*ev), lw=1.4, ls="--", color=line.get_color(),
                    label=f"{arm} (val)")
        drawn += 1
ax.set_xlabel("optimiser step"); ax.set_ylabel("loss")
ax.set_title(f"Training and validation loss, seed {STAGE1_SEED}", fontsize=12)
ax.legend(fontsize=7, ncol=2); ax.grid(alpha=0.25)
fig.tight_layout()
fig.savefig("reports/figures/fig_ablation_loss_curves.png",
            facecolor="white", bbox_inches="tight")
print(f"{drawn} arms plotted -> reports/figures/fig_ablation_loss_curves.png")
plt.show()
''')

code('''
# A validation loss that turned up while training loss kept falling is the thing
# --load-best exists to act on, so it is reported per arm rather than inferred
# from the picture.
print(f"{'arm':<12}{'best val':>10}{'last val':>10}{'at step':>9}   reading")
print("-" * 62)
for arm in ARMS:
    p = curve_path(arm, STAGE1_SEED)
    if not p.exists():
        continue
    ev = [(e["step"], e["eval_loss"])
          for e in json.load(open(p))["log_history"] if "eval_loss" in e]
    if not ev:
        print(f"{arm:<12}{'--':>10}{'--':>10}{'--':>9}   no evaluations")
        continue
    best_step, best = min(ev, key=lambda t: t[1])
    last_step, last = ev[-1]
    note = ("overfitting past step %d" % best_step if last > best * 1.05 and
            last_step > best_step else "still improving at the end")
    print(f"{arm:<12}{best:>10.4f}{last:>10.4f}{best_step:>9}   {note}")
''')

# =============================================================== 12. table
md("""
---
# 12. The ablation table

One row per arm, every metric, and the pre-registered verdict. This is the table the
report and slide 6 use.
""")

code('''
def verdict_for(arm):
    """The 298-79 rule, applied to an arm against the reference."""
    if arm == "reference":
        return "control"
    r = FINAL[arm]
    comp = (r.get("comparison") or {}).get("metrics", {}).get(PRIMARY)
    if not comp:
        return "not compared"
    diff, ci, p = comp["diff"], comp["ci95"], comp["p"]
    if diff >= THRESHOLD_FINAL and ci[0] > 0 and p < 0.05:
        return "**better**"
    if diff <= -THRESHOLD_FINAL and ci[1] < 0 and (1 - p) < 0.05:
        return "**worse**"
    # An effect can be statistically detectable and still smaller than the threshold
    # the rule was registered with -- that is what the threshold is for. Calling it a
    # flat "null" would hide a real but small effect, so it gets its own label.
    detectable = (ci[0] > 0 or ci[1] < 0) and min(p, 1 - p) < 0.05
    if detectable:
        return f"below threshold ({diff:+.2f} < {THRESHOLD_FINAL})"
    if len(r["_seeds"]) == 1:
        return "not shown at 1 seed"
    return "null"

METRICS = [PRIMARY, "chrf++_hi_norm", "chrf++", "chrf++_norm", "bleu", "ter", "wer", "rouge_l"]
CM_FIELDS = [("CMI", "cmi_mean_all"), ("SPF", "switch_point_fraction"),
             ("M-index", "m_index")]
COLS = (["Arm", "seeds"] + METRICS + ["spelling gap"] + [n for n, _ in CM_FIELDS] +
        [f"delta {PRIMARY}", "95% CI", "p", "verdict"])
lines = ["| " + " | ".join(COLS) + " |", "|" + "---|" * len(COLS)]

for arm in ["reference"] + [a for a in ORDER if a != "reference"]:
    r, m, seeds = FINAL[arm], FINAL[arm]["metrics"], FINAL[arm]["_seeds"]
    cells = []
    for k in METRICS:
        std = m[k].get("std")
        # `is not None`, not truthiness: a std of exactly 0.000 is what greedy
        # decoding across seeds produces, and it is a result, not a blank.
        cells.append(f"{m[k]['mean']:.3f} ± {std:.3f}" if std is not None
                     else f"{m[k]['mean']:.3f}")
    cells.append(f"{m['chrf++_hi_norm']['mean'] - m[PRIMARY]['mean']:+.3f}")
    for _, field in CM_FIELDS:
        v = cm_mean(CMF, arm, seeds, field)
        cells.append(f"{v:.2f}" if field == "cmi_mean_all" else f"{v:.4f}")
    # The same comparison the verdict is drawn from. The 2026-12-02 L4 run printed the
    # raw chrF++ paired bootstrap under this header; the verdicts were unaffected, the
    # three columns were wrong, and reports/ablation_m2.md was regenerated from the json.
    comp = (r.get("comparison") or {}).get("metrics", {}).get(PRIMARY)
    cells += ([f"{comp['diff']:+.3f}",
               f"[{comp['ci95'][0]:+.3f}, {comp['ci95'][1]:+.3f}]",
               f"{comp['p']:.4f}"] if comp else ["—", "—", "—"])
    cells.append(verdict_for(arm))
    lines.append(f"| `{arm}` | {len(seeds)} | " + " | ".join(cells) + " |")

# The human references, measured by the same tagger on the same sources. Without this
# row an arm's CMI is a number with nothing to be high or low against.
lines.append("| *human references* | — | " + " | ".join(["—"] * (len(METRICS) + 1)) +
             " | " + " | ".join(f"*{human_cm(CMF, f):.2f}*" if f == "cmi_mean_all"
                                else f"*{human_cm(CMF, f):.4f}*" for _, f in CM_FIELDS) +
             " | — | — | — | *target* |")

TABLE = "\\n".join(lines)
print(TABLE)
''')

code('''
spent = 0.0
for f in pathlib.Path("runs").glob("*.json"):
    try:
        spent += json.loads(f.read_text(encoding="utf-8")).get("gpu_hours") or 0
    except (json.JSONDecodeError, OSError):
        continue
abl = sum(json.loads(f.read_text(encoding="utf-8")).get("gpu_hours") or 0
          for f in pathlib.Path("runs").glob("*m2-ablation*.json"))
# Generating the 197 test hypotheses for each arm-seed is ablation GPU time too; those
# runs are logged by generate_zeroshot.py under its own name, with the adapter in config.
abl_gen = sum(r.get("gpu_hours") or 0
              for r in (json.loads(f.read_text(encoding="utf-8"))
                        for f in pathlib.Path("runs").glob("*model2-qlora-0shot*.json"))
              if str(r.get("config", {}).get("adapter", "")).startswith("out/abl-"))
stage2_actual = sum(arm_cost(a, sd) for a in STAGE2 for sd in PREREG["stage2_seeds"])
BUDGET_HELD = stage2_actual <= PREREG["stage2_budget_gpu_h"]

P2 = ("SUPPORTED" if FINAL["attn_only"]["metrics"][PRIMARY]["mean"]
      < FINAL["reference"]["metrics"][PRIMARY]["mean"] else "REFUTED")

report = {
    "issue": "298-74",
    "preregistration": PREREG,
    "head_commit": HEAD,
    "gpu": GPU, "profile": PROFILE, "effective_batch": BSZ * ACCUM,
    "stage1_seed": STAGE1_SEED, "promoted": promoted, "stage2_arms": STAGE2,
    "primary_metric": PRIMARY,
    "metric_validity": V,
    "promotion_threshold": THRESHOLD,
    "verdict_threshold": THRESHOLD_FINAL,
    "predictions": {"P1_epochs_curve": P1, "P2_attention_only": P2},
    "epochs_curve": curve,
    "arms": {a: {"seeds": FINAL[a]["_seeds"], "metrics": FINAL[a]["metrics"],
                 "comparison": FINAL[a].get("comparison"),
                 "cmi": cm_mean(CMF, a, FINAL[a]["_seeds"]),
                 "verdict": verdict_for(a), "config": ARMS[a]["flags"]}
             for a in ARMS},
    "gpu_hours": {"this_ablation": round(abl, 3), "generation": round(abl_gen, 3),
                  "stage2_estimated": round(est, 3), "stage2_actual": round(stage2_actual, 3),
                  "stage2_budget": PREREG["stage2_budget_gpu_h"], "budget_held": BUDGET_HELD,
                  "project_total": round(spent, 3), "allocation": 165},
}
pathlib.Path("reports").mkdir(exist_ok=True)
pathlib.Path("reports/ablation_m2.json").write_text(
    json.dumps(report, indent=2), encoding="utf-8")

pathlib.Path("reports/ablation_m2.md").write_text(f"""# M2 ablation — what in the recipe did the work

Generated by `notebooks/m2_ablation_study.ipynb` at commit `{HEAD[:12]}` on {GPU}.
Primary metric **{PRIMARY}** (registered {PREREG['metric_registered']},
`reports/metric_registration_2026-12-01.md`); validity on this corpus: CEILING
{V['ceiling']:.3f} vs SHUFFLE {V['shuffle']:.3f}, **{'ACCEPTED' if V['accepted'] else 'REJECTED'}**.
Promotion threshold **{THRESHOLD}** (the rule's floor, frozen before any arm ran,
`out/ablation_preregistration.json`); verdict threshold **{THRESHOLD_FINAL}** = max(1.0, 2 x
the reference arm's seed std on {PRIMARY}), computed before any verdict
(`out/ablation_verdict_threshold.json`).

{TABLE}

`spelling gap` is normalised {PRIMARY} minus raw {PRIMARY}: how much of the remaining error
on the produced material is orthographic variation rather than meaning. `delta {PRIMARY}`
is a paired bootstrap against the reference arm over the same test items, 1000 samples,
seed 12345. Raw chrF++ is shown for continuity with Workbook 2; on this corpus untouched
English scores 62.15 on it, so it is not a ranking.

## Pre-registered predictions

| | Claim | Outcome |
|---|---|---|
| P1 | CMI rises with training length and {PRIMARY} does not fall, one recipe held fixed | **{P1}** |
| P2 | attention-only scores below all seven projections on {PRIMARY} | **{P2}** |

## Epochs curve

| epochs | {PRIMARY} | raw chrF++ | CMI |
|---:|---:|---:|---:|
""" + "\\n".join(f"| {p['epochs']} | {p['primary']:.3f} | {p['chrf']:.3f} | {p['cmi']:.2f} |" for p in curve) +
f"""
| *human references* | — | — | *{HUMAN_CMI:.2f}* |

![epochs curve](figures/fig_ablation_epochs_curve.png)

![loss curves](figures/fig_ablation_loss_curves.png)

## Cost

{abl:.3f} GPU-hours of training for this ablation, plus {abl_gen:.3f} generating the
test hypotheses; {spent:.3f} of 165 spent on the project. Stage 2 was estimated at
{est:.3f} GPU-h against the {PREREG['stage2_budget_gpu_h']} soft budget and cost
{stage2_actual:.3f}: the budget **{'held' if BUDGET_HELD else 'did not hold, recorded as a departure'}**.

## What this does not establish

- Arms marked *not shown at 1 seed* were measured once. That is not the same claim as
  "no effect", and it is not reported as one.
- Every arm is a single change from the reference, so these are main effects. No
  interaction between two choices is measured.
- One corpus, one base model, 197 test sources.
- `rank8` holds alpha/r fixed at 2, so it measures capacity at constant update scaling.
""", encoding="utf-8")

# The generations, the run records and the two report files are the deliverable: small,
# irreplaceable, and /content is not durable. The adapters are gone by now; these are
# what the report and the table are built from.
if PERSIST:
    copied = 0
    for folder, pattern in (("out", "abl.*.txt"),
                            ("out", "ablation_preregistration.json"),
                            ("out", "ablation_verdict_threshold.json"),
                            ("reports", "ablation_m2.*"),
                            ("reports/figures", "fig_ablation_*.png"),
                            ("results", "ablation.jsonl"),
                            ("runs", "*m2-ablation*.json"),
                            ("out/curves", "*.loss_curve.json")):
        dest = PERSIST / "deliverable" / folder
        dest.mkdir(parents=True, exist_ok=True)
        for f in pathlib.Path(folder).glob(pattern):
            shutil.copy2(f, dest / f.name)
            copied += 1
    print(f"copied {copied} files to {PERSIST / 'deliverable'}")
else:
    print("NOT persisted: these files live in /content and die with the runtime. "
          "Download them now.")

print("wrote reports/ablation_m2.json and reports/ablation_m2.md")
print(f"\\nP1 {P1} | P2 {P2}")
print(f"ablation cost {abl:.3f} GPU-h; project total {spent:.3f} of 165")
''')

# =============================================================== 13. close
md("""
---
# 13. What to take off this notebook

**Download before the runtime dies.** The adapters are large and disposable; these are not.

```python
from google.colab import files
for f in ["reports/ablation_m2.json", "reports/ablation_m2.md",
          "out/ablation_preregistration.json",
          "reports/figures/fig_ablation_epochs_curve.png",
          "reports/figures/fig_ablation_loss_curves.png",
          "results/ablation.jsonl"]:
    files.download(f)
```

Also take `runs/*m2-ablation*.json` -- one record per arm per seed, each carrying the
config, the GPU-hours and the loss curve. Those are what make the table checkable by
somebody who did not run it.

### Then, in the repository

1. Commit `reports/ablation_m2.{json,md}`, the two figures, and the run records.
2. **If P1 is supported**, strike the caveat in `reports/m1_m2_comparison.md` -- the one
   saying length was never isolated -- and replace it with a pointer to the epochs curve.
   That is a correction in the project's favour, and it is only honest to make it in the
   same breath as the measurement that earned it.
3. **If P2 is refuted**, correct §4.1's claim about attention-only adapters. It was an
   assertion carried from the literature, and this is the first time the project has
   measured it on its own corpus.
4. Put the ablation table on slide 6 and the epochs curve beside it.

### The honest summary line, whichever way it goes

> Seven single-variable arms, a threshold frozen before the first run, and a promotion
> rule that spent the second and third seeds only where they could buy significance.
> The arms that moved the metric are named with a paired-bootstrap interval; the arms
> that did not are reported as measured once, not as measured to be irrelevant.
""")


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    p.add_argument("--out", default=str(REPO_ROOT / "notebooks" / "m2_ablation_study.ipynb"))
    args = p.parse_args(argv)

    nb = {"cells": cells,
          "metadata": {"kernelspec": {"display_name": "Python 3", "language": "python",
                                      "name": "python3"},
                       "language_info": {"name": "python"},
                       "accelerator": "GPU", "colab": {"provenance": []}},
          "nbformat": 4, "nbformat_minor": 5}
    out = pathlib.Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(nb, indent=1) + "\n", encoding="utf-8")
    n_md = sum(1 for c in cells if c["cell_type"] == "markdown")
    print(f"wrote {out} ({len(cells)} cells: {n_md} markdown, {len(cells) - n_md} code)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
