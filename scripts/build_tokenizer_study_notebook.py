#!/usr/bin/env python3
"""
Generate notebooks/tokenizer_root_cause_study.ipynb.

The notebook is generated rather than hand-edited for the same reason the figures
are: a notebook nobody can regenerate cannot be checked against the repository it
claims to describe, and a hand-edited .ipynb accumulates stale output nobody
notices. Every code cell here is `ast.parse`d at build time, so a syntax error
cannot reach Colab.

What the notebook does, and why it is shaped this way
-----------------------------------------------------
It answers one question the Team Meeting 2 feedback asked for directly: **is the
cost of Romanized Hinglish a property of the script, of the lexicon, or of
compute?**

The project already measures two of those. What it has never done is separate
them *across tokenizers*, which is the measurement that decides whether the
bottleneck is fixable by choosing a different backbone. A two-tokenizer probe run
on 15 November found Devanagari fertility varying 3.10x (Qwen 4.636, mBART 1.493)
while spelling-variant burden varied 1.09x (1.832, 1.681). If that holds across a
wider panel it is the project's central result, and it is cheap: tokenizer
properties need no GPU.

The GPU half tests the link that matters. Burden varying across tokenizers is
only interesting if burden *predicts* downstream quality. Zero-shot generation
across N backbones gives N points for that correlation at inference cost only.

**On zero-shot.** It is used here as an instrument, not as a proposed model. The
feedback to drop prompting as a technique is accepted; measuring an untrained
backbone is how you read the tokenizer's effect before adaptation confounds it.

Usage
-----
  python3 scripts/build_tokenizer_study_notebook.py
  -> notebooks/tokenizer_root_cause_study.ipynb
"""

import argparse
import ast
import json
import pathlib
import sys

REPO_ROOT = pathlib.Path(__file__).resolve().parent.parent
BRANCH = "main"
REPO = "https://github.com/298A-Team-2-Topic-23/Low-Resource-and-Code-Switched-Language-Systems.git"

cells = []


def md(text):
    cells.append({"cell_type": "markdown", "metadata": {},
                  "source": text.strip("\n").splitlines(keepends=True)})


def code(text):
    body = text.strip("\n")
    if not any(l.lstrip().startswith(("!", "%")) for l in body.splitlines()):
        ast.parse(body)          # fail the build, not the demonstration
    cells.append({"cell_type": "code", "metadata": {}, "execution_count": None,
                  "outputs": [], "source": body.splitlines(keepends=True)})


# ----------------------------------------------------------------- 0. framing

md(f"""
# Where does the cost come from?

### A tokenizer-level root-cause study for Romanized Hinglish

**The question.** Quality drops on English→Romanized Hinglish. Three explanations compete:
the **script** the text is written in, the **lexicon** (one word, many spellings), and
**compute**. This notebook separates the first two across a panel of tokenizers, then tests
whether what it finds predicts downstream quality.

**Why this is the right experiment.** Script cost and spelling cost are both measurable without
training anything — they are properties of a tokenizer. If script cost varies across tokenizers
but spelling cost does not, then one problem is solved by picking a different backbone and the
other is not. That distinction decides what the rest of the project should work on.

**What is claimed and what is not.** Zero-shot generation is used here as an *instrument* for
reading a tokenizer's effect before adaptation confounds it. It is not proposed as a model.

**Structure.** Part A is CPU only and takes about a minute. Part B needs a GPU and is inference
only — no training. Part C scores and plots.

| Part | Needs GPU | What it produces |
|---|---|---|
| A — tokenizer panel | no | fertility and burden per tokenizer x slice; the decomposition |
| B — model panel | **yes** | per-byte NLL and zero-shot output per backbone |
| C — analysis | no | the burden-to-quality correlation, tables, figures |

Runtime → Change runtime type → **GPU** before Part B.
""")

# ----------------------------------------------------------- 1. provenance

md("""
## 1 · Provenance

Nothing below is reportable without this cell. It records what ran, on what, from which commit.
""")

code(f'''
import json, os, platform, subprocess, sys, time, textwrap
from datetime import datetime, timezone

RUN = {{"started_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "python": platform.python_version(), "platform": platform.platform()}}

try:
    import torch
    RUN["torch"] = torch.__version__
    RUN["cuda"] = torch.cuda.is_available()
    if torch.cuda.is_available():
        p = torch.cuda.get_device_properties(0)
        RUN["gpu"] = f"{{p.name}}, {{p.total_memory / 2**30:.1f}} GB, compute {{p.major}}.{{p.minor}}"
        # is_bf16_supported() counts EMULATED bf16 by default, so a T4 answers True
        # and then runs through a software path. Ask for native support only.
        try:
            RUN["bf16_native"] = torch.cuda.is_bf16_supported(including_emulation=False)
        except TypeError:
            RUN["bf16_native"] = torch.cuda.get_device_capability()[0] >= 8
    else:
        RUN["gpu"] = None
        print("No GPU. Part A still runs; Part B will stop with a clear message.")
except ImportError:
    RUN["torch"] = None
    print("torch not installed yet - the install cell below handles it.")

print(json.dumps(RUN, indent=2))
''')

# ------------------------------------------------------------- 2. the repo

md(f"""
## 2 · Clone and install

Pinned versions, for the reason recorded in `notebooks/m1_m2_colab.ipynb`: an unpinned
`transformers` resolves to 5.x in Colab and breaks `TrainingArguments`.
""")

code(f'''
import pathlib, subprocess, sys, os

REPO   = "{REPO}"
BRANCH = "{BRANCH}"
ROOT   = pathlib.Path("/content/lrcs")

if ROOT.exists():
    import shutil; shutil.rmtree(ROOT)      # a stale clone is silently the wrong branch
subprocess.run(["git", "clone", "--depth", "1", "--branch", BRANCH, REPO, str(ROOT)], check=True)
os.chdir(ROOT)
sys.path.insert(0, str(ROOT / "src"))

HEAD = subprocess.run(["git", "rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip()
RUN["commit"] = HEAD
print("cwd:", os.getcwd(), "| HEAD:", HEAD[:12])

need = ("analysis/tokenizer_fertility.py", "evaluation/run_eval.py",
        "scripts/fetch_data.py", "analysis/spelling_variants.tsv",
        "src/lrcs/analysis/codemixing.py")
missing = [f for f in need if not pathlib.Path(f).exists()]
assert not missing, f"missing on this branch: {{missing}}"
print("all required sources present")
''')

code('''
# sentencepiece is >=0.2.1, not ==0.2.0, and the reason is worth recording: 0.2.0's
# newest wheel is cp312. Colab has since moved to Python 3.13, so pip found no wheel,
# fell back to building from source, and died for want of a C++ toolchain. 0.2.1
# onwards ships cp39 through cp315. Every other pin here is pure-python or ships
# broad wheels, so this was the only one exposed.
%pip install -q "transformers==4.57.6" "tokenizers>=0.22" "sentencepiece>=0.2.1" \\
               "sacrebleu==2.6.0" "bitsandbytes>=0.47" "accelerate==1.10.1" \\
               protobuf matplotlib

import sys, transformers
print("python      ", ".".join(str(v) for v in sys.version_info[:3]))
print("transformers", transformers.__version__)
assert transformers.__version__.startswith("4."), (
    f"transformers {transformers.__version__} is loaded but 4.x is required.\\n"
    "Runtime -> Restart session, then run from the top. A pip install cannot replace a "
    "module this session has already imported.")

# Three of the seven tokenizers are SentencePiece-based. Without it they do not fail
# loudly -- they fail at load time and get recorded as skips, and the panel quietly
# becomes four rows including neither the reproduced baseline nor the Indic model.
# Better to say so here, where it can still be fixed.
try:
    import sentencepiece
    print("sentencepiece", sentencepiece.__version__)
except ImportError:
    print("\\nsentencepiece did NOT install. mBART-cc25, mT5-base and IndicBART all need "
          "it,\\nso the tokenizer panel will come out as 4 rows of 7, missing the "
          "reproduced\\nbaseline and the Indic-specialised model. Part A's spread figures "
          "would be\\ncomputed over a different panel than the one the writeup describes."
          "\\n\\nIf pip tried to BUILD it rather than download a wheel, that is this bug "
          "again:\\ncheck the Python version printed above against the wheels on PyPI.")
''')

# ------------------------------------------------------------- 3. the data

md("""
## 3 · Corpus and slices

`fetch_data.py` pulls HinGE at a pinned revision and verifies its SHA-256. The four slices are
the ones requirement AI-6 names: English, Devanagari Hindi, Romanized Hindi, Hinglish.
""")

code('''
def run(cmd, **kw):
    print("$", " ".join(str(c) for c in cmd))
    return subprocess.run([str(c) for c in cmd], **kw).returncode

assert run([sys.executable, "scripts/fetch_data.py", "--only", "hinge"]) == 0
assert run([sys.executable, "scripts/fetch_data.py", "--verify", "--only", "hinge"]) == 0

import shutil
shutil.copyfile("data/raw/hinge/HinGE.csv", "data/raw/hinge.csv")

SLICES = {name: f"data/slices/{name}.txt"
          for name in ("en", "hi_deva", "hi_roman", "hinglish")}
for name, path in SLICES.items():
    n = sum(1 for _ in open(path, encoding="utf-8"))
    print(f"  {name:<10} {n:>6,} lines")

# hi_roman is a 30-line team fixture: no corpus here has a Romanised-Hindi column.
# It is kept because AI-6 names four slices, and flagged wherever it is used.
SMALL_SLICES = {n for n, p in SLICES.items()
                if sum(1 for _ in open(p, encoding="utf-8")) < 100}
if SMALL_SLICES:
    print(f"\\n  NOTE: {sorted(SMALL_SLICES)} under 100 lines - indicative, not corpus-grade.")
''')

# ------------------------------------------------------- 4. pre-registration

md("""
## 4 · Pre-registration

**Run this before looking at any result.** It writes the decision rules to disk so the
interpretation cannot drift to fit what came out. §4.4 of the report commits the project to this
practice; this is the same discipline applied to a new experiment.

The rules state what each outcome would *mean*, including the outcome that would weaken the
project's own hypothesis.
""")

code('''
DECISION_RULES = {
  "registered_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
  "commit": RUN.get("commit"),
  "H1": {
    "claim": "Script cost is tokenizer-dependent; spelling cost is not.",
    "test":  "ratio of max/min across the panel, for hi_deva fertility vs spelling_variant_burden",
    "supports_H1":  "fertility ratio >= 2.0 AND burden ratio <= 1.25",
    "refutes_H1":   "burden ratio >= 2.0  (spelling cost is also a backbone choice)",
    "inconclusive": "anything else - reported as inconclusive, not reinterpreted",
  },
  "H2": {
    "claim": "Spelling burden predicts zero-shot quality across backbones.",
    "test":  "Spearman rho between spelling_variant_burden and zero-shot chrF++",
    "supports_H2":  "rho <= -0.6 with n >= 4 backbones",
    "refutes_H2":   "rho >= 0 (higher burden does not cost quality)",
    "inconclusive": "n < 4, or |rho| < 0.6 - a weak link is reported as weak",
  },
  "H2_prime": {
    "amended": "2026-12-01",
    "metric": "chrf++_hi",
    "claim": ("Pretraining exposure, not tokenizer burden, is the first-order predictor of "
              "zero-shot produced-Hindi quality across backbones."),
    "test":  ("Spearman rho of per-byte NLL, and of spelling_variant_burden, each against "
              "zero-shot chrf++_hi over the same backbones"),
    "supports_H2_prime": "rho(NLL, chrf++_hi) <= -0.6 AND rho(burden, chrf++_hi) > -0.6, with n >= 4",
    "refutes_H2_prime":  "rho(burden, chrf++_hi) <= -0.6 AND rho(NLL, chrf++_hi) > -0.6, with n >= 4",
    "inconclusive": "n < 4, both predictors clear -0.6, or neither does - reported as such",
    "not_judged_if": ("the chrf++_hi validity rule (CEILING > SHUFFLE, PRIMARY_METRIC in "
                      "evaluation/run_eval.py) is REJECTED on this corpus"),
    "motivation": ("The first run of this notebook (2026-12-01) was re-scored post hoc on "
                   "chrf++_hi after that metric replaced raw chrF++ as the primary: "
                   "rho(burden, chrf++_hi) = +0.8 and rho(NLL, chrf++_hi) = -1.0 over four "
                   "backbones, the reverse of H2 on raw chrF++. That re-analysis was computed "
                   "after the metric was chosen. It is the reason this rule exists, not "
                   "evidence for it; this rule is judged on a fresh run."),
  },
  "H2_prime_wide": {
    "registered": "2026-12-02",
    "metric": "chrf++_hi",
    "claim": ("H2_prime holds out of sample: on four backbones whose produced-Hindi quality "
              "was unknown when this rule was written, pretraining exposure (per-byte NLL on "
              "Hinglish) predicts chrf++_hi and spelling-variant burden does not."),
    "held_out_labels": ["Mistral-7B", "Aya-expanse-8B", "Airavata-7B", "Qwen3-8B"],
    "in_sample_labels": ["Qwen2.5-7B", "Llama-3.1-8B", "Gemma-2-9B", "BLOOMZ-7b1"],
    "in_sample_prior": {
        "source": "results/tokenizer_study_20261201T210340Z/out/scores.json (greedy; byte-identical to the first run)",
        "chrf_hi":      {"Qwen2.5-7B": 13.32, "Llama-3.1-8B": 22.21, "Gemma-2-9B": 9.83, "BLOOMZ-7b1": 6.76},
        "per_byte_nll": {"Qwen2.5-7B": 1.550, "Llama-3.1-8B": 1.485, "Gemma-2-9B": 1.620, "BLOOMZ-7b1": 1.793},
        "burden":       {"Qwen2.5-7B": 1.832, "Llama-3.1-8B": 1.836, "Gemma-2-9B": 1.595, "BLOOMZ-7b1": 1.750},
        "rho_nll_chrf_hi": -1.0, "rho_burden_chrf_hi": 0.8,
    },
    "test": ("Spearman rho of per-byte NLL, and of burden, against zero-shot chrf++_hi over the "
             "pooled panel (in-sample + held-out), AND the sign of rho(NLL, chrf++_hi) over the "
             "four held-out backbones alone"),
    "supports": ("pooled n >= 7 AND rho(NLL, chrf++_hi) <= -0.6 AND rho(burden, chrf++_hi) > -0.6 "
                 "AND rho(NLL, chrf++_hi) < 0 on the held-out four alone"),
    "refutes_pooled":   "pooled n >= 7 AND rho(burden, chrf++_hi) <= -0.6 AND rho(NLL, chrf++_hi) > -0.6",
    "refutes_held_out": "rho(NLL, chrf++_hi) >= 0 on the held-out four alone (exposure fails to transfer)",
    "inconclusive": ("fewer than 3 held-out backbones scored, pooled n < 7, both predictors clear "
                     "-0.6, or neither does - reported as such, never reinterpreted"),
    "not_judged_if": "the chrf++_hi validity rule is REJECTED on this corpus",
    "paired_probe": ("Qwen3-8B and Qwen2.5-7B share a tokenizer family; if Part A measures their "
                     "burdens within 0.02 of each other, H2_prime predicts sign(chrf_hi[Qwen3] - "
                     "chrf_hi[Qwen2.5]) == sign(NLL[Qwen2.5] - NLL[Qwen3]). Reported as a diagnostic, "
                     "not judged: one pair is one pair."),
    "budget_note": "about 0.8 GPU-h on a T4 for 8 backbones (0.36 measured for 4 on 2026-12-01)",
    "motivation": ("The 2026-12-01 H2_prime verdict (SUPPORTS, rho_nll -1.0, n 4) was judged on "
                   "generations byte-identical to the ones that motivated the rule, so it is not "
                   "independent evidence. This rule is the independent test: the four held-out "
                   "backbones were chosen for scale and Hindi exposure before any was run."),
  },
  "notes": [
    "n is small by construction. A correlation over 4-6 points is suggestive, not conclusive,",
    "and is reported that way whatever its sign.",
    "hi_roman is a 30-line fixture; H1 is judged on hi_deva, which is corpus-grade.",
    "H2 stays on raw chrF++ exactly as first registered and is reported beside H2_prime as",
    "the superseded primary's verdict. Neither is re-judged on the other's metric.",
    "H2 and H2_prime are computed over whatever panel ran; their n=4 verdicts of 2026-12-01",
    "stand in results/tokenizer_study_20261201T210340Z/. H2_prime_wide is the held-out test.",
  ],
}
pathlib.Path("out").mkdir(exist_ok=True)
pathlib.Path("out/decision_rules.json").write_text(
    json.dumps(DECISION_RULES, indent=2), encoding="utf-8")
print(json.dumps(DECISION_RULES, indent=2))
''')

# --------------------------------------------------- 5. Part A: tokenizers

md("""
---

# Part A · The tokenizer panel

CPU only. Tokenizers are a few megabytes each; no model weights are loaded.

Some backbones are **gated** on Hugging Face and need an accepted licence plus a token. The panel
records a skip with its reason rather than failing — a missing row is data about availability,
not a crash.
""")

md("""
### 5a · Hugging Face authentication

Llama and Gemma are **gated**: the token alone is not enough, the account behind it must have
accepted each licence. Two minutes, once per account:

| Model | Accept the licence at |
|---|---|
| Llama-3.1-8B-Instruct | huggingface.co/meta-llama/Llama-3.1-8B-Instruct |
| Gemma-2-9B-it | huggingface.co/google/gemma-2-9b-it |
| aya-expanse-8b (wider panel, auto-approved on click) | huggingface.co/CohereLabs/aya-expanse-8b |
| Airavata (wider panel, auto-approved on click) | huggingface.co/ai4bharat/Airavata |

Mistral-7B-Instruct-v0.3 and Qwen3-8B are open.

Then create a **read** token at huggingface.co/settings/tokens.

**Do not paste the token into a cell.** In Colab use the key icon in the left sidebar, add a
secret named `HF_TOKEN`, and enable notebook access. The cell below reads it from there, and
falls back to a hidden prompt. Either way the token never appears in the saved notebook.
""")

code('''
from getpass import getpass

HF_TOKEN = ""
try:                                    # Colab secret: the key icon, left sidebar
    from google.colab import userdata
    HF_TOKEN = userdata.get("HF_TOKEN") or ""
    if HF_TOKEN:
        print("token loaded from Colab secrets")
except Exception:
    pass
if not HF_TOKEN:
    HF_TOKEN = os.environ.get("HF_TOKEN") or ""
if not HF_TOKEN:
    HF_TOKEN = getpass("HF token (input hidden, leave blank to skip gated models): ").strip()

if HF_TOKEN:
    os.environ["HF_TOKEN"] = HF_TOKEN
    from huggingface_hub import login, whoami
    login(token=HF_TOKEN, add_to_git_credential=False)
    try:
        who = whoami(token=HF_TOKEN)
        print(f"authenticated as {who.get(\'name\')}")
    except Exception as exc:
        print(f"token present but whoami failed: {str(exc)[:110]}")
else:
    print("No token. Gated models will be skipped with a recorded reason; the open "
          "panel still stands.")
''')

code('''
# Licence acceptance is per-account and separate from the token, so check it
# before spending GPU time rather than failing midway through the panel.
from huggingface_hub import HfApi

GATED = ["meta-llama/Llama-3.1-8B-Instruct", "google/gemma-2-9b-it",
         "CohereLabs/aya-expanse-8b", "ai4bharat/Airavata"]
ACCESS = {}
if HF_TOKEN:
    api = HfApi(token=HF_TOKEN)
    for repo in GATED:
        try:
            api.model_info(repo)
            ACCESS[repo] = "ok"
            print(f"  ok      {repo}")
        except Exception as exc:
            msg = str(exc).split("\\n")[0][:120]
            ACCESS[repo] = msg
            print(f"  BLOCKED {repo}\\n          {msg}")
            print(f"          accept the licence at https://huggingface.co/{repo}")
else:
    for repo in GATED:
        ACCESS[repo] = "no token supplied"
''')

code('''
# repo id -> short label.
#
# Two panels, because they answer different questions and have different
# fairness requirements.
#
#   TOKENIZER panel: scale is irrelevant. A tokenizer is a tokenizer, so a 560M
#   model's vocabulary is as legitimate a data point as a 9B model's.
#
#   GENERATION panel: scale is NOT irrelevant. Comparing a 560M model against a
#   9B one conflates tokenizer quality with capacity, which would make the
#   burden-to-quality correlation meaningless. The generation panel is therefore
#   restricted to 7-9B instruction-tuned models.
TOKENIZER_PANEL = {
    "Qwen/Qwen2.5-7B-Instruct":         "Qwen2.5-7B",    # the project's backbone
    "facebook/mbart-large-cc25":        "mBART-cc25",    # the reproduced baseline
    "google/mt5-base":                  "mT5-base",      # multilingual SentencePiece
    "bigscience/bloomz-560m":           "BLOOMZ",        # multilingual, includes Hindi
    "ai4bharat/IndicBARTSS":            "IndicBART",     # Indic-specialised
    "meta-llama/Llama-3.1-8B-Instruct": "Llama-3.1-8B",  # gated
    "google/gemma-2-9b-it":             "Gemma-2-9B",    # gated
    # The wider panel of 2026-12-02: four more scale-matched backbones, held out for
    # H2' (section 4). Each is measured under its own tokenizer; Qwen3 is kept separate
    # from Qwen2.5 on purpose, so the two tokenizers are compared rather than assumed equal.
    "mistralai/Mistral-7B-Instruct-v0.3": "Mistral-7B",     # open
    "CohereLabs/aya-expanse-8b":          "Aya-expanse-8B", # auto-gated, multilingual incl. Hindi
    "ai4bharat/Airavata":                 "Airavata-7B",    # auto-gated, Hindi-extended Llama-2
    "Qwen/Qwen3-8B":                      "Qwen3-8B",       # open, Qwen2.5's tokenizer family
}

# Scale-matched subset for Part B. Parameter counts are stated so the constraint
# is visible rather than implied.
# Each entry is (label, billions of parameters, the Part A repo whose tokenizer
# this model uses). The third field is normally the model itself; it differs only
# where a model shares its tokenizer with a cheaper checkpoint measured in Part A.
GENERATION_PANEL = {
    "Qwen/Qwen2.5-7B-Instruct":         ("Qwen2.5-7B",   7.6, "Qwen/Qwen2.5-7B-Instruct"),
    "meta-llama/Llama-3.1-8B-Instruct": ("Llama-3.1-8B", 8.0, "meta-llama/Llama-3.1-8B-Instruct"),
    "google/gemma-2-9b-it":             ("Gemma-2-9B",   9.2, "google/gemma-2-9b-it"),
    # The fourth point H2's rule requires. Part A measures bloomz-560m because it
    # is a small download, but the two checkpoints share one BLOOM tokenizer, so
    # the burden measured there is this model's burden. The gate cell below proves
    # that at run time instead of asking the reader to take it on trust.
    "bigscience/bloomz-7b1":            ("BLOOMZ-7b1",   7.1, "bigscience/bloomz-560m"),
    # Held out for H2'_wide. Their chrf++_hi was unknown when the rule below was written.
    "mistralai/Mistral-7B-Instruct-v0.3": ("Mistral-7B",     7.2, "mistralai/Mistral-7B-Instruct-v0.3"),
    "CohereLabs/aya-expanse-8b":          ("Aya-expanse-8B", 8.0, "CohereLabs/aya-expanse-8b"),
    "ai4bharat/Airavata":                 ("Airavata-7B",    6.9, "ai4bharat/Airavata"),
    "Qwen/Qwen3-8B":                      ("Qwen3-8B",       8.2, "Qwen/Qwen3-8B"),
}
_sizes = [v[1] for v in GENERATION_PANEL.values()]
print("tokenizer panel :", len(TOKENIZER_PANEL), "entries")
print(f"generation panel: {len(GENERATION_PANEL)} entries, {min(_sizes):.1f}-{max(_sizes):.1f}B "
      f"(scale-matched, ratio {max(_sizes) / min(_sizes):.2f})")
''')

code('''
from transformers import AutoTokenizer

def load_tokenizer(repo):
    """Return (tokenizer, None) or (None, reason). A gate is data, not an error."""
    try:
        kw = {"trust_remote_code": False}
        if HF_TOKEN:
            kw["token"] = HF_TOKEN
        return AutoTokenizer.from_pretrained(repo, **kw), None
    except Exception as exc:                      # noqa: BLE001 - we want the reason
        msg = str(exc).split("\\n")[0][:140]
        kind = ("gated / needs licence acceptance" if "gated" in msg.lower()
                or "401" in msg or "403" in msg else type(exc).__name__)
        return None, f"{kind}: {msg}"

AVAILABLE, SKIPPED = {}, {}
for repo, label in TOKENIZER_PANEL.items():
    tok, why = load_tokenizer(repo)
    if tok is None:
        SKIPPED[label] = why
        print(f"  skip  {label:<14} {why[:88]}")
    else:
        AVAILABLE[repo] = label
        print(f"  ok    {label:<14} vocab {len(tok):,}")
    del tok

assert len(AVAILABLE) >= 2, "need at least two tokenizers for a comparison"
print(f"\\n{len(AVAILABLE)} available, {len(SKIPPED)} skipped")
''')

code('''
# Reuse the project's own measurement rather than reimplementing it: the same
# definitions produced every fertility number already in the report.
cmd = [sys.executable, "analysis/tokenizer_fertility.py"]
for name, path in SLICES.items():
    cmd += ["--corpus", f"{name}={path}"]
for repo in AVAILABLE:
    cmd += ["--tokenizer", repo]
cmd += ["--out", "out/fertility_panel.csv"]

t0 = time.time()
assert run(cmd) == 0, "fertility panel failed"
print(f"\\npanel computed in {time.time() - t0:.1f}s on CPU")
''')

code('''
import csv, collections

rows = list(csv.DictReader(open("out/fertility_panel.csv", encoding="utf-8")))
LABEL = dict(AVAILABLE)
P = collections.defaultdict(dict)
for r in rows:
    P[LABEL.get(r["tokenizer"], r["tokenizer"])][r["slice"]] = r

def val(label, slice_, field):
    return float(P[label][slice_][field])

hdr = f"{'tokenizer':<14}{'burden':>9}{'en':>8}{'hi_deva':>9}{'hi_roman':>10}{'hinglish':>10}{'deva/en':>9}"
print(hdr); print("-" * len(hdr))
for label in P:
    b  = val(label, "en", "spelling_variant_burden")
    en = val(label, "en", "fertility")
    hd = val(label, "hi_deva", "fertility")
    hr = val(label, "hi_roman", "fertility")
    hg = val(label, "hinglish", "fertility")
    print(f"{label:<14}{b:>9.3f}{en:>8.3f}{hd:>9.3f}{hr:>10.3f}{hg:>10.3f}{hd/en:>8.2f}x")
''')

# ------------------------------------------------- 6. the decomposition

md("""
## 6 · The decomposition

The claim under test: **script cost moves with the tokenizer, spelling cost does not.**

Fertility is a per-slice property and compares tokenizers directly. Burden is computed from the
72-group spelling lexicon and needs no corpus, so it is comparable across tokenizers by
construction. Both ratios are max/min across the panel.
""")

code('''
import statistics as st

deva  = {l: val(l, "hi_deva", "fertility") for l in P}
hing  = {l: val(l, "hinglish", "fertility") for l in P}
burd  = {l: val(l, "en", "spelling_variant_burden") for l in P}

def spread(d):
    lo, hi = min(d.values()), max(d.values())
    return hi / lo, min(d, key=d.get), max(d, key=d.get)

r_deva, lo_d, hi_d = spread(deva)
r_hing, lo_h, hi_h = spread(hing)
r_burd, lo_b, hi_b = spread(burd)

print(f"Devanagari fertility   {r_deva:>5.2f}x  ({lo_d} {deva[lo_d]:.3f} -> {hi_d} {deva[hi_d]:.3f})")
print(f"Hinglish fertility     {r_hing:>5.2f}x  ({lo_h} {hing[lo_h]:.3f} -> {hi_h} {hing[hi_h]:.3f})")
print(f"Spelling burden        {r_burd:>5.2f}x  ({lo_b} {burd[lo_b]:.3f} -> {hi_b} {burd[hi_b]:.3f})")

rule = DECISION_RULES["H1"]
if r_deva >= 2.0 and r_burd <= 1.25:
    verdict = "SUPPORTS H1: script cost is a backbone choice; spelling cost is not."
elif r_burd >= 2.0:
    verdict = "REFUTES H1: spelling cost is also a backbone choice."
else:
    verdict = "INCONCLUSIVE under the pre-registered rule. Reported as such."
print("\\n" + "=" * 78); print(verdict); print("=" * 78)

H1 = {"deva_ratio": r_deva, "hinglish_ratio": r_hing, "burden_ratio": r_burd,
      "verdict": verdict, "n_tokenizers": len(P), "rule": rule}
pathlib.Path("out/h1_decomposition.json").write_text(json.dumps(H1, indent=2), encoding="utf-8")
''')

code('''
# Which spellings are expensive, and is that consistent across tokenizers?
# A cost that every tokenizer pays is a property of the writing system, not of one vendor.
var_rows = list(csv.DictReader(open("out/fertility_panel.variants.csv", encoding="utf-8")))
by_group = collections.defaultdict(dict)
for r in var_rows:
    lab = LABEL.get(r["tokenizer"], r["tokenizer"])
    key = r.get("group") or r.get("canonical") or r.get("word")
    cost = r.get("mean_tokens") or r.get("tokens_per_form") or r.get("burden")
    if key and cost:
        by_group[key][lab] = float(cost)

universal = {g: v for g, v in by_group.items() if len(v) == len(P)}
if universal:
    ranked = sorted(universal.items(), key=lambda kv: -st.mean(kv[1].values()))
    print(f"{'group':<14}{'mean':>7}{'min':>7}{'max':>7}   paid by every tokenizer?")
    print("-" * 62)
    for g, v in ranked[:12]:
        m, lo, hi = st.mean(v.values()), min(v.values()), max(v.values())
        print(f"{g:<14}{m:>7.2f}{lo:>7.2f}{hi:>7.2f}   {'yes' if lo > 1.01 else 'no'}")
    paid_by_all = sum(1 for _, v in universal.items() if min(v.values()) > 1.01)
    print(f"\\n{paid_by_all} of {len(universal)} groups cost more than one token on EVERY tokenizer.")
else:
    print("variant-level detail not available in this build of the fertility tool")
''')

# ------------------------------------------------------ 7. Part B: GPU

md("""
---

# Part B · The model panel  ·  needs a GPU

Part A establishes how tokenizers differ. **That only matters if the difference reaches
downstream quality**, which is what this part measures.

Two measurements per backbone, both inference only:

1. **Per-byte negative log-likelihood** on the Hinglish test references. Per-*token* NLL is not
   comparable across models with different vocabularies — per-byte is, which is why requirement
   AI-7 commits to it. This is the measurement that links a tokenizer property to model
   behaviour without any training.
2. **Zero-shot chrF++** on the same test set, as the instrument described at the top.

Models load sequentially in 4-bit and are freed between runs. Budget roughly 5–8 minutes each on
a T4, less on an A100.
""")

code('''
import torch, gc

if not torch.cuda.is_available():
    raise SystemExit(
        "Part B needs a GPU.\\n"
        "Runtime -> Change runtime type -> GPU, then run from the top.\\n"
        "Part A\'s results are already written to out/ and are complete without it.")

VRAM = torch.cuda.get_device_properties(0).total_memory / 2**30
A100 = VRAM > 30 and RUN.get("bf16_native")

# Precision is chosen from the card and then held FIXED across the panel. A
# per-model choice would confound the comparison: a model scored in bf16 against
# one scored in fp16 differs for a reason that has nothing to do with its
# tokenizer, which is the variable under study.
if A100:
    DTYPE, BATCH, NLL_LIMIT = torch.bfloat16, 16, 400
    print(f"{VRAM:.0f} GB with native bf16 -> bf16, batch {BATCH}")
else:
    DTYPE, BATCH, NLL_LIMIT = torch.float16, 4, 200
    print(f"{VRAM:.0f} GB -> fp16, batch {BATCH}. Smaller batches and a shorter NLL pass.")

# 4-bit NF4 throughout, on every card. On an A100 the weights would fit in bf16,
# but mixing quantisation across the panel would be the same confound as mixing
# precision. Consistency matters more here than fidelity.
RUN["precision"] = {"dtype": str(DTYPE), "quantisation": "nf4-double",
                    "batch": BATCH, "nll_limit": NLL_LIMIT, "a100_path": bool(A100)}

# A backbone is runnable when the tokenizer it is scored against loaded in Part A.
GEN_PANEL = [r for r in GENERATION_PANEL if GENERATION_PANEL[r][2] in AVAILABLE]
blocked  = [r for r in GENERATION_PANEL if GENERATION_PANEL[r][2] not in AVAILABLE]

# generation label -> the Part A label carrying its fertility and burden
TOK_SOURCE = {v[0]: TOKENIZER_PANEL[v[2]] for v in GENERATION_PANEL.values()}

print("\\ngeneration panel:")
for r in GEN_PANEL:
    lab, b, tsrc = GENERATION_PANEL[r]
    note = "" if tsrc == r else f"   tokenizer measured as {TOKENIZER_PANEL[tsrc]}"
    print(f"  ok      {lab:<14} {b:.1f}B{note}")
for r in blocked:
    lab, _, tsrc = GENERATION_PANEL[r]
    print(f"  missing {lab:<14} {ACCESS.get(tsrc, \'tokenizer unavailable\')[:70]}")

# Where a burden is borrowed from another checkpoint, prove the tokenizers really
# are the same one. If they are not, the borrowed number is meaningless and the
# backbone leaves the panel -- which is better than a quietly wrong H2 point.
PROBE = "Kuch log out-of-the-way jagah par jate hain, kyunki \\u0935\\u0939 \\u0926\\u0942\\u0930 \\u0939\\u0948."
for r in list(GEN_PANEL):
    lab, _, tsrc = GENERATION_PANEL[r]
    if tsrc == r:
        continue
    a, _ = load_tokenizer(r)
    b, _ = load_tokenizer(tsrc)
    same = (a is not None and b is not None and len(a) == len(b)
            and a(PROBE)["input_ids"] == b(PROBE)["input_ids"])
    print(f"  check   {lab:<14} shares {TOKENIZER_PANEL[tsrc]}\'s tokenizer: {same}")
    if not same:
        GEN_PANEL.remove(r)
        SKIPPED[lab] = f"tokenizer differs from {TOKENIZER_PANEL[tsrc]}; borrowed burden invalid"
    del a, b

sizes = [GENERATION_PANEL[r][1] for r in GEN_PANEL]
if sizes and max(sizes) / min(sizes) > 1.5:
    print(f"\\nWARNING: panel spans {min(sizes):.1f}-{max(sizes):.1f}B. The correlation "
          "will partly measure capacity, not tokenizer. Say so when reporting it.")
if len(GEN_PANEL) < 4:
    print(f"\\nNOTE: {len(GEN_PANEL)} backbones. H2\'s rule needs n>=4; with fewer, the "
          "verdict cell reports inconclusive by construction.")
''')

code('''
from transformers import AutoModelForCausalLM, BitsAndBytesConfig

QUANT = BitsAndBytesConfig(load_in_4bit=True, bnb_4bit_quant_type="nf4",
                           bnb_4bit_use_double_quant=True,
                           bnb_4bit_compute_dtype=DTYPE)

def free(*objs):
    for o in objs:
        del o
    gc.collect(); torch.cuda.empty_cache()

def load_causal(repo):
    kw = {"quantization_config": QUANT, "device_map": "auto", "torch_dtype": DTYPE}
    if HF_TOKEN:
        kw["token"] = HF_TOKEN
    tok = AutoTokenizer.from_pretrained(repo, **({"token": HF_TOKEN} if HF_TOKEN else {}))
    if tok.pad_token is None:
        tok.pad_token = tok.eos_token
    return AutoModelForCausalLM.from_pretrained(repo, **kw), tok

@torch.no_grad()
def per_byte_nll(model, tok, lines, limit=None):
    """Sum NLL over a corpus, divided by its length in BYTES.

    Per-token NLL rewards a tokenizer that simply uses fewer, longer tokens.
    Per-byte does not: the denominator is the text itself, identical for every
    model, so two models with different vocabularies become comparable.
    """
    limit = NLL_LIMIT if limit is None else limit
    total_nll, total_bytes = 0.0, 0
    for line in lines[:limit]:
        line = line.strip()
        if not line:
            continue
        ids = tok(line, return_tensors="pt").input_ids.to(model.device)
        if ids.shape[1] < 2:
            continue
        out = model(ids, labels=ids)
        total_nll += out.loss.item() * (ids.shape[1] - 1)
        total_bytes += len(line.encode("utf-8"))
    return total_nll / total_bytes if total_bytes else float("nan")
''')

code('''
SYSTEM = ("You translate English into Hinglish: conversational Hindi-English code-mixed text "
          "written in the Roman alphabet. Keep common English words in English. Never use "
          "Devanagari script. Reply with the translation only.")

def build_prompt(tok, src):
    """Gemma has no system role, so the instruction is folded into the user turn.

    Each model gets its own chat template, which is the correct comparison: a
    model is entitled to the prompt format it was trained on. The *instruction*
    is identical across the panel; only the framing differs.
    """
    msgs = [{"role": "system", "content": SYSTEM},
            {"role": "user", "content": f"Translate to Hinglish:\\n{src}"}]
    try:
        # Qwen3 reasons by default and would spend the token budget inside <think>;
        # templates that do not know the variable ignore it (extra kwargs go to Jinja).
        return tok.apply_chat_template(msgs, add_generation_prompt=True, tokenize=False,
                                       enable_thinking=False)
    except Exception:
        pass
    try:                                    # no system role (Gemma): fold it in
        merged = [{"role": "user", "content": f"{SYSTEM}\\n\\nTranslate to Hinglish:\\n{src}"}]
        return tok.apply_chat_template(merged, add_generation_prompt=True, tokenize=False,
                                       enable_thinking=False)
    except Exception:                       # no template at all: plain completion
        return f"{SYSTEM}\\n\\nEnglish: {src}\\nHinglish:"

@torch.no_grad()
def zero_shot(model, tok, sources, max_new_tokens=96, batch=None):
    """Batched greedy generation.

    One sentence at a time leaves an A100 almost entirely idle; batching is the
    difference between minutes and tens of minutes across a panel. Padding must
    be on the LEFT for decoder-only generation -- with right padding the model
    continues from pad tokens and the output is garbage.
    """
    batch = batch or BATCH
    side = tok.padding_side
    tok.padding_side = "left"
    outs = []
    try:
        for i in range(0, len(sources), batch):
            chunk = sources[i:i + batch]
            prompts = [build_prompt(tok, s) for s in chunk]
            enc = tok(prompts, return_tensors="pt", padding=True,
                      truncation=True, max_length=1024).to(model.device)
            gen = model.generate(**enc, max_new_tokens=max_new_tokens, do_sample=False,
                                 pad_token_id=tok.pad_token_id)
            for j in range(len(chunk)):
                text = tok.decode(gen[j][enc.input_ids.shape[1]:], skip_special_tokens=True)
                outs.append(next((l.strip() for l in text.strip().splitlines()
                                  if l.strip()), ""))
            if i == 0:
                print(f"    [{min(batch, len(sources))}/{len(sources)}] {outs[0][:72]}")
    finally:
        tok.padding_side = side
    return outs
''')

code('''
# Test sources and their reference sets, built from the frozen splits.
assert run([sys.executable, "scripts/run_pipeline.py", "--input", "data/raw/hinge.csv",
            "--seed", "42", "--no-figures"]) == 0
assert run([sys.executable, "scripts/build_sft_data.py"]) == 0

REFS_PATH = "data/sft/hinge/test_references.jsonl"
refs_recs = [json.loads(l) for l in open(REFS_PATH, encoding="utf-8") if l.strip()]
SOURCES  = [r["english"] for r in refs_recs]
HINGLISH = [l.strip() for l in open(SLICES["hinglish"], encoding="utf-8") if l.strip()]
print(f"{len(SOURCES)} test sources, {sum(len(r['references']) for r in refs_recs)} references")

N_SOURCES = int(os.environ.get("N_SOURCES", len(SOURCES)))   # lower it for a smoke pass
SOURCES_RUN = SOURCES[:N_SOURCES]
pathlib.Path("out/test.en.txt").write_text("\\n".join(SOURCES_RUN) + "\\n", encoding="utf-8")
if N_SOURCES < len(SOURCES):
    kept = [l for l in open(REFS_PATH, encoding="utf-8") if l.strip()][:N_SOURCES]
    REFS_PATH = "out/test_references.subset.jsonl"
    pathlib.Path(REFS_PATH).write_text("".join(kept), encoding="utf-8")
    print(f"NOTE: running on a {N_SOURCES}-source subset - not the reportable test set.")
''')

code('''
# Each backbone writes its own record the moment it finishes. A dropped Colab
# session then costs one model, not the panel: loading alone runs 10-14 minutes
# per model on a T4, so restarting four from scratch is most of a GPU-hour.
MODEL_RESULTS = {}
for f in sorted(pathlib.Path("out").glob("model.*.json")):
    rec = json.loads(f.read_text(encoding="utf-8"))
    hyp = pathlib.Path(rec["hyp_file"])
    if hyp.exists() and len(hyp.read_text(encoding="utf-8").splitlines()) == len(SOURCES_RUN):
        MODEL_RESULTS[rec["label"]] = rec
        print(f"resuming: {rec['label']} already complete ({rec['gpu_hours']:.3f} GPU-h)")
    else:
        print(f"discarding {f.name}: its generations are missing or short")
        f.unlink()

for repo in GEN_PANEL:
    label = GENERATION_PANEL[repo][0]
    if label in MODEL_RESULTS:
        continue
    print(f"\\n=== {label} ===")
    t0 = time.time()
    try:
        model, tok = load_causal(repo)
    except Exception as exc:                   # noqa: BLE001
        print(f"  load failed: {str(exc).splitlines()[0][:120]}")
        SKIPPED[label] = f"load failed: {type(exc).__name__}"
        continue
    load_s = time.time() - t0

    t1 = time.time(); nll = per_byte_nll(model, tok, HINGLISH); nll_s = time.time() - t1
    print(f"  per-byte NLL {nll:.4f}   ({nll_s:.0f}s)")

    t2 = time.time(); hyps = zero_shot(model, tok, SOURCES_RUN); gen_s = time.time() - t2
    out_path = f"out/zeroshot.{label.replace('/', '_')}.txt"
    pathlib.Path(out_path).write_text("\\n".join(hyps) + "\\n", encoding="utf-8")
    print(f"  generated {len(hyps)} lines ({gen_s:.0f}s) -> {out_path}")
    print(f"  sample: {hyps[0][:90]}")

    MODEL_RESULTS[label] = {
        "label": label, "repo": repo, "per_byte_nll": nll, "hyp_file": out_path,
        "tokenizer_from": TOK_SOURCE[label],
        "seconds": {"load": round(load_s, 1), "nll": round(nll_s, 1), "gen": round(gen_s, 1)},
        "gpu_hours": round((load_s + nll_s + gen_s) / 3600, 4),
    }
    pathlib.Path(f"out/model.{label}.json").write_text(
        json.dumps(MODEL_RESULTS[label], indent=2), encoding="utf-8")
    free(model, tok)

pathlib.Path("out/model_panel.json").write_text(
    json.dumps(MODEL_RESULTS, indent=2), encoding="utf-8")
print(f"\\n{len(MODEL_RESULTS)} backbones measured, "
      f"{sum(v['gpu_hours'] for v in MODEL_RESULTS.values()):.3f} GPU-hours")
''')

# ----------------------------------------------- 8. Part C: metric suite

md("""
---

# Part C · Scoring, with a wider metric suite

The feedback asked for more than chrF++. Each metric below answers a different question about the
*same* output, which is the point — a single scalar cannot separate "wrong word" from "wrong
spelling" from "wrong meaning".

| Metric | What it isolates | Direction |
|---|---|---|
| **chrF++_hi** | chrF++ over what was *produced*: tokens retained from the English source are masked from hypothesis and references. **Primary since 2026-12-01** (`reports/metric_registration_2026-12-01.md`); untouched English scores 0 by construction | higher |
| **chrF++** | character n-gram overlap, the primary until 2026-12-01; H2 is judged on it as registered | higher |
| chrF++ normalised | the same with spelling variants collapsed | higher |
| **spelling gap** = normalised − raw | **how much of the error is orthographic, not semantic** | lower is better |
| BLEU | exact word match; understates here by design | higher |
| ROUGE-L | longest common subsequence, recall-leaning | higher |
| WER | word-level edit operations | lower |
| **TER** | edit operations normalised by reference length | lower |
| **CMI / SPF / M-index** | is it code-switching *like a person*, not just scoring well | toward human |
| **per-byte NLL** | model cost, comparable across vocabularies | lower |

The spelling gap is the one worth watching: it is this project's own instrument for separating
orthographic error from semantic error, and it is why normalised chrF++ exists.

**None of these numbers can be read on its own.** HinGE's references are code-mixed, and a
code-mixed Hindi–English sentence keeps long runs of English. So a system that returns its input
unchanged already overlaps the reference heavily, and chrF++ rewards it for doing nothing. The next
cell therefore scores two things that are not systems:

* the **floor** — the English source, submitted untouched;
* the **ceiling** — one human reference judged against the *other* human references for the same
  source, which is what a real translator scores on this metric.

If the floor comes out above the ceiling, chrF++ on this corpus is ranking English retention rather
than translation quality, and the backbone ordering it produces is an ordering of how much English
each model left alone. That would not be a flaw in the run; it would be the most useful thing the
run has to say, and the verdict cells below report it as such. The ranking then belongs to the
code-mixing metrics — CMI, SPF, M-index — which copying cannot win.
""")

code('''
from sacrebleu.metrics import CHRF, BLEU, TER

_chrf, _bleu, _ter = CHRF(word_order=2), BLEU(), TER()

sys.path.insert(0, str(pathlib.Path("evaluation").resolve()))
import run_eval                                     # the project's committed harness
assert hasattr(run_eval, "hi_stats") and run_eval.PRIMARY_METRIC["metric"] == "chrf++_hi", (
    "this checkout's evaluation/run_eval.py predates the 2026-12-01 metric registration; "
    "H2' cannot be judged on it. Pull main.")
from lrcs.analysis.codemixing import cmi, spf, m_index, LANG_TAGS
from lrcs.data.clean import hindi_markers, tag_tokens
from lrcs.lexicon import load_variant_groups

MARKERS = hindi_markers(load_variant_groups("analysis/spelling_variants.tsv"))
REF_SETS = [r["references"] for r in refs_recs][:len(SOURCES_RUN)]

def ref_streams(sets):
    width = max(len(s) for s in sets)
    return [[(s[i] if i < len(s) else None) for s in sets] for i in range(width)]

STREAMS = ref_streams(REF_SETS)

def score_system(hyps, sources, sets=None):
    """Every metric for one system. Multi-reference where the metric supports it.

    `sets` replaces the reference sets. The human anchor needs it: scoring a
    reference against the set that contains it returns 100 and measures nothing.
    """
    ref_sets = REF_SETS if sets is None else sets
    streams  = STREAMS  if sets is None else ref_streams(ref_sets)
    out = {}
    out["chrf++"] = _chrf.corpus_score(hyps, streams).score
    out["bleu"]   = _bleu.corpus_score(hyps, streams).score
    # TER and ROUGE-L/WER take the best-matching reference per item, as section 4.4
    # commits. Each reference goes in as a one-element list: sacreBLEU rejects a bare
    # string. Handing it the whole set instead would NOT be the same number -- it takes
    # the minimum edits but divides by the mean reference length, which is a different
    # rule from the one section 4.4 registered.
    out["ter"]    = st.mean([min(_ter.sentence_score(h, [s]).score for s in rs)
                             for h, rs in zip(hyps, ref_sets)])
    norm_h = [run_eval.normalise(h) for h in hyps]
    norm_s = [[run_eval.normalise(r) for r in s] for s in ref_sets]
    out["chrf++_norm"] = _chrf.corpus_score(norm_h, ref_streams(norm_s)).score
    out["spelling_gap"] = out["chrf++_norm"] - out["chrf++"]
    # The primary, from the harness itself: retained English masked against each
    # pair's source, then chrF++ on what is left. Not re-implemented here, so the
    # number is the one every --ref-jsonl scoring run in the repository reports.
    out["chrf++_hi"] = run_eval.score_from_stats(
        "chrf++_hi", run_eval.hi_stats(hyps, sources, ref_sets))
    out["chrf++_hi_norm"] = run_eval.score_from_stats(
        "chrf++_hi", run_eval.hi_stats(hyps, sources, ref_sets, normalised=True))
    out["spelling_gap_hi"] = out["chrf++_hi_norm"] - out["chrf++_hi"]
    # code-mixing: is it switching like a person?
    tagged = [[t for _, t in tag_tokens(h, s, MARKERS)] for h, s in zip(hyps, sources)]
    out["cmi"] = st.mean([cmi(t) for t in tagged])
    spfs = [spf(t) for t in tagged if spf(t) is not None]
    out["spf"] = st.mean(spfs) if spfs else float("nan")
    out["m_index"] = st.mean([m_index(t) for t in tagged])
    resolved = sum(sum(1 for x in t if x in LANG_TAGS) for t in tagged)
    words    = sum(sum(1 for x in t if x != "punct") for t in tagged)
    out["tagger_coverage"] = resolved / words if words else float("nan")
    out["devanagari_outputs"] = sum(
        1 for h in hyps if any("\\u0900" <= c <= "\\u097f" for c in h))
    return out

# Anchors, scored by the scorer above so they sit on the same scale as every
# system. Two of them matter:
#
#   FLOOR    the English source, untouched. HinGE's references keep long English
#            spans, so returning the input unchanged already scores.
#   CEILING  reference #1 judged against the OTHER human references for the same
#            source -- what a real translator scores on this metric.
#
# The ceiling is computed on the 194 sources that have a second reference, so the
# floor is recomputed on that same subset to make the pair comparable. If the
# floor outscores the human, chrF++ is not ranking translation quality on this
# corpus; it is ranking how much English was left in place. That is a result
# about the metric, and it governs how every other number here may be read.
MULTI = [i for i, s in enumerate(REF_SETS) if len(s) >= 2]
HELD  = [REF_SETS[i][1:] for i in MULTI]
SUB_SRC = [SOURCES_RUN[i] for i in MULTI]

ANCHORS = {
    "English source (FLOOR)":      (score_system(SOURCES_RUN, SOURCES_RUN), len(REF_SETS)),
    "human translator (CEILING)":  (score_system([REF_SETS[i][0] for i in MULTI],
                                                 SUB_SRC, sets=HELD), len(MULTI)),
    "English source, same subset": (score_system(SUB_SRC, SUB_SRC, sets=HELD), len(MULTI)),
}
FLOOR = ANCHORS["English source (FLOOR)"][0]["chrf++"]
CEIL_H = ANCHORS["human translator (CEILING)"][0]["chrf++"]
CEIL_E = ANCHORS["English source, same subset"][0]["chrf++"]

# The harness's own anchors, on every metric, including the primary's SHUFFLE --
# a human translating the wrong sentence -- and the validity verdict registered
# with chrF++_hi: CEILING must beat SHUFFLE or the metric is rejected on this
# corpus and nothing is ranked on it. Computed by evaluation/run_eval.py so it is
# the same verdict every scoring run prints.
HARNESS_ANCHORS = run_eval.anchors(SOURCES_RUN, REF_SETS)
VALIDITY = HARNESS_ANCHORS.get("validity")
FLOOR_HI = HARNESS_ANCHORS["floor"]["metrics"]["chrf++_hi"]
CEIL_HI = VALIDITY["ceiling"] if VALIDITY else float("nan")
SHUF_HI = VALIDITY["shuffle"] if VALIDITY else float("nan")
SHUF_RAW = HARNESS_ANCHORS["shuffle"]["metrics"]["chrf++"] if VALIDITY else float("nan")

print("anchors, computed on the same scorer:")
hdr = f"  {'anchor':<28}{'n':>5}{'chrF++_hi':>11}{'chrF++':>9}{'BLEU':>8}{'TER':>8}{'CMI':>8}{'SPF':>8}"
print(hdr); print("  " + "-" * (len(hdr) - 2))
for name, (s, n) in ANCHORS.items():
    print(f"  {name:<28}{n:>5}{s['chrf++_hi']:>11.2f}{s['chrf++']:>9.2f}{s['bleu']:>8.2f}"
          f"{s['ter']:>8.2f}{s['cmi']:>8.2f}{s['spf']:>8.4f}")
if VALIDITY:
    print(f"  {'wrong sentence (SHUFFLE)':<28}{len(MULTI):>5}{SHUF_HI:>11.2f}{SHUF_RAW:>9.2f}")

print(f"\\nchrF++_hi (primary): floor {FLOOR_HI:.2f} by construction, human ceiling "
      f"{CEIL_HI:.2f}, shuffle {SHUF_HI:.2f}")
if VALIDITY is None:
    print("=> no multi-reference subset: the validity rule cannot be applied here.")
elif VALIDITY["accepted"]:
    print(f"=> validity ACCEPTED: the ceiling beats the shuffle by {CEIL_HI - SHUF_HI:.2f}; "
          "the primary separates content from Hindi-ness on this corpus.")
else:
    print("=> validity REJECTED: a human translating the right sentence does not beat one\\n"
          "   translating the wrong one. chrF++_hi measures Hindi-ness here, not content.\\n"
          "   H2' is NOT JUDGED below, and no backbone is ranked on the primary.")

gap = CEIL_E - CEIL_H
print(f"\\nchrF++ floor = {FLOOR:.2f} on all {len(REF_SETS)} sources.")
print(f"On the {len(MULTI)} multi-reference sources, untouched English scores "
      f"{CEIL_E:.2f} and a human translator {CEIL_H:.2f}.")
if gap > 0:
    print(f"=> Doing nothing beats a human by {gap:.2f} chrF++. On this corpus the metric\\n"
          f"   ranks English retention, not translation. Report chrF++ only beside these\\n"
          f"   two anchors, and rank systems on the code-mixing metrics.")
else:
    print(f"=> The human clears the do-nothing baseline by {-gap:.2f} chrF++; the metric "
          "separates translation from copying here.")
''')

code('''
def copy_rate(hyps, sources):
    """Fraction of outputs returned verbatim. The floor's score, made legible."""
    return sum(1 for h, s in zip(hyps, sources) if h.strip() == s.strip()) / len(sources)

SCORES = {}
for label, info in MODEL_RESULTS.items():
    hyps = [l.rstrip("\\n") for l in open(info["hyp_file"], encoding="utf-8")]
    hyps = (hyps + [""] * len(SOURCES_RUN))[:len(SOURCES_RUN)]
    s = score_system(hyps, SOURCES_RUN)
    s["per_byte_nll"] = info["per_byte_nll"]
    # Burden and fertility come from Part A, under the label of the tokenizer this
    # backbone actually uses -- which is its own, except where one was borrowed.
    tok_label = TOK_SOURCE.get(label, label)
    s["tokenizer_from"] = tok_label
    s["burden"] = burd.get(tok_label, float("nan"))
    s["hinglish_fertility"] = hing.get(tok_label, float("nan"))
    s["copy_rate"] = copy_rate(hyps, SOURCES_RUN)
    s["vs_floor"] = s["chrf++"] - FLOOR
    SCORES[label] = s

# The floor goes in the table, not in a footnote. A system below it is beaten by
# returning the English unchanged, and that has to be visible in the ranking
# itself rather than left for the reader to work out.
FLOOR_ROW = dict(ANCHORS["English source (FLOOR)"][0])
FLOOR_ROW.update(per_byte_nll=float("nan"), burden=float("nan"),
                 hinglish_fertility=float("nan"), copy_rate=1.0, vs_floor=0.0)
# The shuffle is not a system and was not scored by score_system (its references
# belong to a different source), so only the two chrF++ columns are filled.
SHUF_ROW = {c: float("nan") for c in FLOOR_ROW}
SHUF_ROW.update({"chrf++": SHUF_RAW, "chrf++_hi": SHUF_HI})

# Sorted on the primary. Raw chrF++ stays in the table with its floor so the
# reader can see the two orderings disagree, which on this corpus they do.
cols = ["chrf++_hi", "chrf++", "vs_floor", "copy_rate", "bleu", "ter", "cmi", "spf",
        "spelling_gap_hi", "per_byte_nll", "burden"]
hdr = f"{'system':<16}" + "".join(f"{c:>16}" for c in cols)
print(hdr); print("-" * len(hdr))
rows_all = list(SCORES.items()) + [("** FLOOR **", FLOOR_ROW)]
if VALIDITY:
    rows_all.append(("** SHUFFLE **", SHUF_ROW))
for label, s in sorted(rows_all, key=lambda kv: -kv[1]["chrf++_hi"]):
    print(f"{label:<16}" + "".join(f"{s[c]:>16.3f}" for c in cols))

below = [l for l, s in SCORES.items() if s["vs_floor"] < 0]
print(f"\\n{len(below)} of {len(SCORES)} backbones score below the do-nothing floor on raw chrF++"
      + (": " + ", ".join(below) if below else ""))
print(f"human translator on raw chrF++: {CEIL_H:.2f}  "
      f"(untouched English on the same subset: {CEIL_E:.2f})")
if VALIDITY:
    under = [l for l, s in SCORES.items() if s["chrf++_hi"] < SHUF_HI]
    print(f"on chrF++_hi: human {CEIL_HI:.2f}, shuffle {SHUF_HI:.2f}; "
          f"{len(under)} of {len(SCORES)} backbones below the shuffle"
          + (": " + ", ".join(under) if under else ""))

pathlib.Path("out/scores.json").write_text(json.dumps(
    {"systems": SCORES,
     "anchors": {k: {"scores": v[0], "n_sources": v[1]} for k, v in ANCHORS.items()},
     "harness_anchors": HARNESS_ANCHORS, "validity": VALIDITY,
     "floor_chrf": FLOOR, "human_ceiling_chrf": CEIL_H,
     "english_on_ceiling_subset_chrf": CEIL_E,
     "floor_chrf_hi": FLOOR_HI, "human_ceiling_chrf_hi": CEIL_HI, "shuffle_chrf_hi": SHUF_HI},
    indent=2), encoding="utf-8")
''')

# ------------------------------------------------------- 9. H2 verdict

md("""
## 9 · Does burden predict quality?

The pre-registered rule is Spearman ρ ≤ −0.6 with n ≥ 4 to support H2. **n is small by
construction** — one point per backbone — so this is reported as suggestive whatever it shows.
A bootstrap interval over backbones is included to make the fragility visible rather than
implied.
""")

code('''
import random

def spearman(xs, ys):
    def rank(v):
        order = sorted(range(len(v)), key=lambda i: v[i])
        r = [0.0] * len(v)
        for pos, i in enumerate(order):
            r[i] = pos + 1.0
        return r
    rx, ry = rank(xs), rank(ys)
    mx, my = st.mean(rx), st.mean(ry)
    num = sum((a - mx) * (b - my) for a, b in zip(rx, ry))
    den = (sum((a - mx) ** 2 for a in rx) * sum((b - my) ** 2 for b in ry)) ** 0.5
    return num / den if den else float("nan")

labels = [l for l in SCORES if not (SCORES[l]["burden"] != SCORES[l]["burden"])]
x = [SCORES[l]["burden"] for l in labels]
y = [SCORES[l]["chrf++"] for l in labels]
n = len(labels)

if n >= 3:
    rho = spearman(x, y)
    rng = random.Random(12345)
    boot = []
    for _ in range(2000):
        idx = [rng.randrange(n) for _ in range(n)]
        if len(set(idx)) > 2:
            boot.append(spearman([x[i] for i in idx], [y[i] for i in idx]))
    boot.sort()
    lo, hi = boot[int(0.025 * len(boot))], boot[int(0.975 * len(boot))]
    print(f"n = {n} backbones")
    print(f"Spearman rho(burden, chrF++) = {rho:+.3f}   95% CI [{lo:+.3f}, {hi:+.3f}]")
    rho_nll = spearman([SCORES[l]["per_byte_nll"] for l in labels], y)
    print(f"Spearman rho(per-byte NLL, chrF++) = {rho_nll:+.3f}")

    # The registered rule, applied exactly as written. Both the support and the
    # refutation branches need n >= 4: the rule lists "n < 4" under inconclusive,
    # so a three-point panel cannot refute H2 any more than it can support it.
    if n >= 4 and rho <= -0.6:
        v = "SUPPORTS H2: higher spelling burden tracks lower zero-shot quality."
    elif n >= 4 and rho >= 0:
        v = "REFUTES H2: burden does not cost quality in this panel."
    else:
        v = f"INCONCLUSIVE under the pre-registered rule (n={n}, rho={rho:+.3f})."
    print("\\n" + "=" * 78); print(v); print("=" * 78)
    print("\\nn is small by construction. Read this as a direction, not a coefficient.")

    # H2's dependent variable is chrF++, and the anchor cell may have just shown
    # that chrF++ ranks English retention on this corpus. Where it has, the
    # registered correlation is reported unchanged -- it is what was registered --
    # and a second one is reported beside it on a dependent variable that copying
    # cannot win: distance from the human code-mixing index. That second number is
    # EXPLORATORY. It was chosen after seeing the data and settles nothing.
    HUMAN_CMI = ANCHORS["human translator (CEILING)"][0]["cmi"]
    d = [abs(SCORES[l]["cmi"] - HUMAN_CMI) for l in labels]
    rho_cmi = spearman(x, d)
    rho_copy = spearman([SCORES[l]["copy_rate"] for l in labels], y)
    print(f"\\nexploratory, not the registered test (human CMI = {HUMAN_CMI:.2f}):")
    print(f"  rho(burden, |CMI - human|) = {rho_cmi:+.3f}   "
          "+ a heavier burden switches less like a person, - more like one")
    print(f"  rho(copy rate, chrF++)     = {rho_copy:+.3f}   "
          "near +1 means the metric is ranking copying")
    if CEIL_E > CEIL_H:
        print("  chrF++ is below its own do-nothing floor for a human translator, so the\\n"
              "  registered H2 verdict above is a statement about English retention.")

    pathlib.Path("out/h2_correlation.json").write_text(json.dumps(
        {"n": n, "labels": labels, "rho_burden_chrf": rho, "ci95": [lo, hi],
         "rho_nll_chrf": rho_nll, "verdict": v,
         "exploratory": {"human_cmi": HUMAN_CMI, "rho_burden_cmi_distance": rho_cmi,
                         "rho_copyrate_chrf": rho_copy,
                         "note": "chosen after seeing the data; not the registered test"},
         "metric_caveat": {"floor_chrf": FLOOR, "human_ceiling_chrf": CEIL_H,
                           "english_on_same_subset_chrf": CEIL_E,
                           "chrf_ranks_retention": bool(CEIL_E > CEIL_H)}},
        indent=2), encoding="utf-8")
else:
    print(f"Only {n} backbones scored - too few for a correlation. Reported as not tested.")
''')

# ------------------------------------------------------- 9b. H2' verdict

md("""
## 9b · H2′ — which predictor, on the primary?

Registered in section 4 beside H1 and H2, on chrF++_hi. Two predictors measured in this
same session — spelling-variant burden from Part A and per-byte NLL from Part B — against
the quality of what each backbone *produced*. The rule names which of the two has to clear
−0.6 and which has to miss it. Both clearing, or neither, is inconclusive and is reported
as such. If the validity cell above rejected the metric, this cell judges nothing.

H2 above is **not** re-judged here. It stays on raw chrF++ exactly as first registered.
""")

code('''
# H2' -- the registered rule in section 4, applied as written. Same spearman(),
# same bootstrap over backbones, same seed as H2 so the two intervals are comparable.
y_hi = [SCORES[l]["chrf++_hi"] for l in labels]
nll  = [SCORES[l]["per_byte_nll"] for l in labels]

def boot_ci(xs, ys, seed=12345, samples=2000):
    rng = random.Random(seed)
    out = []
    for _ in range(samples):
        idx = [rng.randrange(len(xs)) for _ in range(len(xs))]
        if len(set(idx)) > 2:
            out.append(spearman([xs[i] for i in idx], [ys[i] for i in idx]))
    out.sort()
    return [out[int(0.025 * len(out))], out[int(0.975 * len(out))]] if out else [float("nan")] * 2

NAN = float("nan")
if not VALIDITY or not VALIDITY["accepted"]:
    v2 = ("NOT JUDGED: chrf++_hi is rejected by its validity rule on this corpus "
          "(or has no multi-reference subset to apply it to).")
    rho_b = rho_n = NAN; ci_b = ci_n = [NAN, NAN]
    print(v2)
elif n >= 3:
    rho_b, rho_n = spearman(x, y_hi), spearman(nll, y_hi)
    ci_b, ci_n = boot_ci(x, y_hi), boot_ci(nll, y_hi)
    print(f"n = {n} backbones, on chrF++_hi (validity ACCEPTED: ceiling {CEIL_HI:.2f} "
          f"vs shuffle {SHUF_HI:.2f})")
    print(f"Spearman rho(burden,       chrF++_hi) = {rho_b:+.3f}   95% CI [{ci_b[0]:+.3f}, {ci_b[1]:+.3f}]")
    print(f"Spearman rho(per-byte NLL, chrF++_hi) = {rho_n:+.3f}   95% CI [{ci_n[0]:+.3f}, {ci_n[1]:+.3f}]")
    if n >= 4 and rho_n <= -0.6 and rho_b > -0.6:
        v2 = ("SUPPORTS H2': the backbone that models Hinglish text best produces the best "
              "Hindi; burden does not predict it. Pretraining exposure is first-order.")
    elif n >= 4 and rho_b <= -0.6 and rho_n > -0.6:
        v2 = ("REFUTES H2': burden predicts produced-Hindi quality and model fit does not. "
              "Tokenization is first-order after all.")
    else:
        v2 = (f"INCONCLUSIVE under the pre-registered rule (n={n}, rho_burden={rho_b:+.3f}, "
              f"rho_nll={rho_n:+.3f}): both predictors clear -0.6, or neither, or n < 4.")
    print("\\n" + "=" * 78); print(v2); print("=" * 78)
    print("\\nn is small by construction. Read this as a direction, not a coefficient.")
else:
    v2 = f"NOT TESTED: only {n} backbones scored."
    rho_b = rho_n = NAN; ci_b = ci_n = [NAN, NAN]
    print(v2)

pathlib.Path("out/h2_prime_correlation.json").write_text(json.dumps(
    {"metric": "chrf++_hi", "n": n, "labels": labels,
     "validity": VALIDITY,
     "rho_burden_chrf_hi": rho_b, "ci95_burden": ci_b,
     "rho_nll_chrf_hi": rho_n, "ci95_nll": ci_n,
     "verdict": v2,
     "rule": DECISION_RULES["H2_prime"],
     "h2_on_raw_chrf_unchanged": {"rho_burden_chrf": rho if n >= 3 else NAN,
                                  "note": "H2's verdict is in out/h2_correlation.json, as registered"}},
    indent=2), encoding="utf-8")
''')

# ------------------------------------------------- 9c. H2' wide, held out

md("""
## 9c · H2′ wide — the held-out test

Registered in section 4 on 2026-12-02 with four backbones named before any of them ran:
Mistral-7B-Instruct-v0.3, aya-expanse-8b, Airavata, Qwen3-8B. The 2026-12-01 verdict in 9b was
judged on generations byte-identical to the ones that motivated the rule, so it could not be
independent. This cell is. The rule needs the pooled correlation to clear −0.6 for one
predictor and miss it for the other, *and* exposure to keep its sign on the held-out four
alone. Either failure is reported as what it is.
""")

code('''
WIDE = DECISION_RULES["H2_prime_wide"]
held = [l for l in labels if l in WIDE["held_out_labels"]]
in_s = [l for l in labels if l in WIDE["in_sample_labels"]]
missing_held = [l for l in WIDE["held_out_labels"] if l not in labels]
print(f"pooled n = {n}: in-sample {in_s}, held-out {held}")
if missing_held:
    print(f"held-out backbones not scored: {missing_held} "
          f"(see SKIPPED: {[SKIPPED.get(l) for l in missing_held]})")

def _xy(ls, key):
    return [SCORES[l][key] for l in ls], [SCORES[l]["chrf++_hi"] for l in ls]

rho_b_all = rho_n_all = rho_n_held = rho_b_held = NAN
ci_b_all = ci_n_all = [NAN, NAN]
if not VALIDITY or not VALIDITY["accepted"]:
    vw = "NOT JUDGED: chrf++_hi is rejected by its validity rule on this corpus."
elif len(held) < 3 or n < 7:
    vw = (f"INCONCLUSIVE by construction: {len(held)} held-out backbones scored, pooled n = {n}; "
          "the rule needs 3 and 7.")
else:
    rho_b_all, rho_n_all = spearman(*_xy(labels, "burden")), spearman(*_xy(labels, "per_byte_nll"))
    ci_b_all, ci_n_all = boot_ci(*_xy(labels, "burden")), boot_ci(*_xy(labels, "per_byte_nll"))
    rho_b_held, rho_n_held = spearman(*_xy(held, "burden")), spearman(*_xy(held, "per_byte_nll"))
    print(f"pooled   rho(burden, chrF++_hi) = {rho_b_all:+.3f}  95% CI [{ci_b_all[0]:+.3f}, {ci_b_all[1]:+.3f}]")
    print(f"pooled   rho(NLL,    chrF++_hi) = {rho_n_all:+.3f}  95% CI [{ci_n_all[0]:+.3f}, {ci_n_all[1]:+.3f}]")
    print(f"held-out rho(burden, chrF++_hi) = {rho_b_held:+.3f}   (n = {len(held)})")
    print(f"held-out rho(NLL,    chrF++_hi) = {rho_n_held:+.3f}   (n = {len(held)})")
    if rho_n_all <= -0.6 and rho_b_all > -0.6 and rho_n_held < 0:
        vw = ("SUPPORTS H2' out of sample: exposure predicts produced-Hindi quality on backbones "
              "that were not used to write the rule; burden does not.")
    elif rho_n_held >= 0:
        vw = ("REFUTES H2' (held-out): per-byte NLL does not keep its sign on the four new "
              "backbones. Exposure did not transfer.")
    elif rho_b_all <= -0.6 and rho_n_all > -0.6:
        vw = "REFUTES H2' (pooled): burden predicts produced-Hindi quality and model fit does not."
    else:
        vw = (f"INCONCLUSIVE under the pre-registered rule (pooled rho_nll {rho_n_all:+.3f}, "
              f"rho_burden {rho_b_all:+.3f}, held-out rho_nll {rho_n_held:+.3f}).")
    print("\\n" + "=" * 78); print(vw); print("=" * 78)

# The paired probe: two backbones, one tokenizer family. Reported, not judged.
probe = None
if "Qwen3-8B" in SCORES and "Qwen2.5-7B" in SCORES:
    q3, q25 = SCORES["Qwen3-8B"], SCORES["Qwen2.5-7B"]
    d_burden = q3["burden"] - q25["burden"]
    d_hi, d_nll = q3["chrf++_hi"] - q25["chrf++_hi"], q25["per_byte_nll"] - q3["per_byte_nll"]
    same_tok = abs(d_burden) <= 0.02
    holds = ((d_hi > 0) == (d_nll > 0)) if same_tok else None
    probe = {"burden_delta": d_burden, "same_tokenizer_within_0_02": same_tok,
             "chrf_hi_delta_qwen3_minus_qwen25": d_hi, "nll_advantage_qwen3": d_nll,
             "prediction_holds": holds}
    word = {True: "prediction holds", False: "prediction fails", None: "tokenizers differ, probe void"}[holds]
    print(f"\\npaired probe Qwen3 vs Qwen2.5: burden delta {d_burden:+.4f}, "
          f"chrf++_hi delta {d_hi:+.2f}, NLL advantage for Qwen3 {d_nll:+.4f} -> {word}")

pathlib.Path("out/h2_prime_wide_correlation.json").write_text(json.dumps(
    {"metric": "chrf++_hi", "pooled_n": n, "labels": labels, "held_out": held, "in_sample": in_s,
     "held_out_missing": missing_held, "validity": VALIDITY,
     "pooled": {"rho_burden": rho_b_all, "ci95_burden": ci_b_all,
                "rho_nll": rho_n_all, "ci95_nll": ci_n_all},
     "held_out_only": {"rho_burden": rho_b_held, "rho_nll": rho_n_held, "n": len(held)},
     "per_backbone": {l: {k: SCORES[l][k] for k in ("chrf++_hi", "chrf++", "per_byte_nll", "burden", "copy_rate")}
                      for l in labels},
     "paired_probe": probe, "verdict": vw, "rule": WIDE},
    indent=2), encoding="utf-8")
''')

# ----------------------------------------------------------- 10. figures

md("""
## 10 · Figures

Two figures, each making one claim. Exported at 150 dpi for the deck and the report.
""")

code('''
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

INK, MUTED, ACC, WARN = "#16161a", "#5a5a66", "#2a5db0", "#b4420f"
SURFACE, GRID = "#fbfbfd", "#e2e2e8"

# --- Figure 1: the decomposition -------------------------------------------
labels_f = list(P)
fig, ax = plt.subplots(figsize=(10, 5.2), dpi=150)
fig.patch.set_facecolor(SURFACE); ax.set_facecolor(SURFACE)
xs = range(len(labels_f))
w = 0.26
ax.bar([i - w for i in xs], [deva[l] for l in labels_f], w, label="Devanagari Hindi",
       color=WARN, zorder=3)
ax.bar(list(xs),            [hing[l] for l in labels_f], w, label="Hinglish (Roman)",
       color=ACC, zorder=3)
ax.bar([i + w for i in xs], [burd[l] for l in labels_f], w, label="spelling-variant burden",
       color="#6b6b76", zorder=3)
ax.set_xticks(list(xs)); ax.set_xticklabels(labels_f, fontsize=9)
ax.set_ylabel("tokens per word  /  per spelling", fontsize=10, color=INK)
ax.set_title("Script cost moves with the tokenizer. Spelling cost does not.",
             fontsize=13, color=INK, pad=14, loc="left")
ax.text(0, 1.015, f"Devanagari varies {r_deva:.2f}x across the panel; burden varies "
        f"{r_burd:.2f}x.  n = {len(P)} tokenizers, CPU only.",
        transform=ax.transAxes, fontsize=8.5, color=MUTED)
ax.grid(axis="y", color=GRID, zorder=0); ax.set_axisbelow(True)
for s in ("top", "right"): ax.spines[s].set_visible(False)
ax.legend(frameon=False, fontsize=9)
fig.tight_layout(); fig.savefig("out/fig_decomposition.png", facecolor=SURFACE)
print("wrote out/fig_decomposition.png")
plt.close(fig)
''')

code('''
# --- Figure 2: burden against quality --------------------------------------
if len(SCORES) >= 3:
    fig, ax = plt.subplots(figsize=(8.4, 5.2), dpi=150)
    fig.patch.set_facecolor(SURFACE); ax.set_facecolor(SURFACE)
    pts = [(SCORES[l]["burden"], SCORES[l]["chrf++"], l) for l in SCORES
           if SCORES[l]["burden"] == SCORES[l]["burden"]]
    mid = (min(b for b, _, _ in pts) + max(b for b, _, _ in pts)) / 2 if pts else 0
    for b, q, l in pts:
        ax.scatter(b, q, s=90, color=ACC, zorder=3)
        # Points on the right half take their label on the left, or it runs off
        # the axis; the anchor lines are labelled on the left, so they cannot
        # collide with a right-hand point either.
        right = b > mid
        ax.annotate(l, (b, q), textcoords="offset points",
                    xytext=(-10 if right else 10, 5),
                    ha="right" if right else "left", fontsize=9, color=INK)
    ax.margins(x=0.14, y=0.12)
    # The two anchors are drawn on the same axis as the points. Without them the
    # chart invites the reader to rank the backbones top to bottom, which on this
    # corpus is a ranking of how much English each one left alone.
    ax.axhline(FLOOR, color=MUTED, ls="--", lw=1.1, zorder=2)
    ax.text(0.008, FLOOR, f"English left untouched: {FLOOR:.1f}", ha="left", va="bottom",
            transform=ax.get_yaxis_transform(), fontsize=8.5, color=MUTED)
    ax.axhline(CEIL_H, color=WARN, ls=":", lw=1.3, zorder=2)
    ax.text(0.008, CEIL_H, f"a human translator: {CEIL_H:.1f}", ha="left", va="bottom",
            transform=ax.get_yaxis_transform(), fontsize=8.5, color=WARN)

    ax.set_xlabel("spelling-variant burden  (tokens per spelling)", fontsize=10)
    ax.set_ylabel("zero-shot chrF++", fontsize=10)
    ax.set_title("Does a costlier tokenizer produce worse Hinglish?",
                 fontsize=13, color=INK, pad=14, loc="left")
    sub = (f"Spearman rho = {rho:+.3f}, 95% CI [{lo:+.3f}, {hi:+.3f}], n = {n}. "
           "Zero-shot is an instrument here, not a proposed model.")
    ax.text(0, 1.015, sub, transform=ax.transAxes, fontsize=8.5, color=MUTED)
    ax.grid(color=GRID, zorder=0); ax.set_axisbelow(True)
    for s in ("top", "right"): ax.spines[s].set_visible(False)
    fig.tight_layout(); fig.savefig("out/fig_burden_vs_quality.png", facecolor=SURFACE)
    print("wrote out/fig_burden_vs_quality.png")
    plt.close(fig)
else:
    print("fewer than 3 scored backbones - correlation figure skipped")
''')

# ------------------------------------------------------------- 11. export

md("""
## 11 · Export

One zip, with a manifest recording what ran, on what hardware, from which commit, and which
tokenizers were unavailable and why. A result without that is not reportable.
""")

code('''
RUN["finished_at"] = datetime.now(timezone.utc).isoformat(timespec="seconds")
RUN["tokenizers_available"] = list(AVAILABLE.values())
RUN["tokenizers_skipped"] = SKIPPED
RUN["n_sources_scored"] = len(SOURCES_RUN)
RUN["gpu_hours"] = round(sum(v["gpu_hours"] for v in MODEL_RESULTS.values()), 4)
RUN["decision_rules"] = DECISION_RULES
pathlib.Path("out/run_manifest.json").write_text(json.dumps(RUN, indent=2), encoding="utf-8")

import zipfile
z = pathlib.Path("/content/tokenizer_study.zip")
with zipfile.ZipFile(z, "w", zipfile.ZIP_DEFLATED) as zf:
    for p in sorted(pathlib.Path("out").rglob("*")):
        if p.is_file():
            zf.write(p, p.as_posix()); print("  +", p)

print(f"\\n{z}  ({z.stat().st_size / 1024:.0f} KB)")
print(f"GPU-hours this session: {RUN['gpu_hours']:.4f}")
if SKIPPED:
    print("\\nUnavailable, recorded rather than hidden:")
    for k, v in SKIPPED.items():
        print(f"  {k:<14} {v[:92]}")

try:
    from google.colab import files
    files.download(str(z))
except Exception:
    print("\\n(not in Colab - download out/ manually)")
''')

md("""
---

## What to take from this

Read the two verdict cells, not the prettiest number.

- **H1** says whether the script problem and the spelling problem are the same kind of problem.
  If script cost varies across tokenizers and spelling cost does not, then one is a procurement
  decision and the other is a research problem — and the project is about the second.
- **H2** says whether that research problem actually costs quality. With n of 4–6 it is a
  direction, not a coefficient, and the bootstrap interval is there to keep you honest about it.
  It is judged on raw chrF++, as first registered — and on this corpus raw chrF++ ranks English
  retention, which the anchor cell will have shown. Read it as what it is.
- **H2′** asks the same question on the primary, chrF++_hi, with two predictors in competition:
  does the quality of the Hindi a backbone *produces* follow how costly its tokenizer finds
  Hindi spellings, or how well it already models Hinglish text? The first is tokenization; the
  second is pretraining exposure. That is the root-cause question, and the rule says in advance
  which answer counts as which.

If any of them comes out against the hypothesis, that is the result. The rules were written to disk
before the numbers existed, so there is nothing to argue with.
""")


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    p.add_argument("--out", default=str(REPO_ROOT / "notebooks" /
                                        "tokenizer_root_cause_study.ipynb"))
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
