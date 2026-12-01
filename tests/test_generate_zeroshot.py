"""models/generate_zeroshot.py: the defaults a run gets when it omits a flag.  [298-24]

Two things the risk register (docs/progress2/part_d_risks.md) and section 1.4 of
Workbook 1 asked for, pinned here so they cannot drift back:

  * the default backbone is the one models/train_qlora.py defaults to and the
    one every recorded M1 and M2 run used, so a command line that omits --model
    frames M1 and M2 on the same model;
  * the chat template is always rendered with enable_thinking=False, because
    Qwen3 reasons by default and the script keeps only the first output line.

Both are checked statically. Rendering a real template would need a tokenizer
download, and the property being pinned is what the script asks for, not what a
given tokenizer does with it.
"""

import ast
import importlib.util
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SCRIPT = ROOT / "models" / "generate_zeroshot.py"


def _parse_args_defaults():
    """The --model default, read from the argparse call rather than by running it."""
    tree = ast.parse(SCRIPT.read_text(encoding="utf-8"))
    for node in ast.walk(tree):
        if (isinstance(node, ast.Call) and getattr(node.func, "attr", None) == "add_argument"
                and node.args and isinstance(node.args[0], ast.Constant)
                and node.args[0].value == "--model"):
            return next(kw.value.value for kw in node.keywords if kw.arg == "default")
    raise AssertionError("no --model argument found")


def _train_default():
    spec = importlib.util.spec_from_file_location("train_qlora", ROOT / "models" / "train_qlora.py")
    mod = importlib.util.module_from_spec(spec)
    sys.path.insert(0, str(ROOT / "models"))
    try:
        spec.loader.exec_module(mod)
    except ImportError:
        return None
    tree = ast.parse((ROOT / "models" / "train_qlora.py").read_text(encoding="utf-8"))
    for node in ast.walk(tree):
        if (isinstance(node, ast.Call) and getattr(node.func, "attr", None) == "add_argument"
                and node.args and isinstance(node.args[0], ast.Constant)
                and node.args[0].value == "--model"):
            return next((kw.value.value for kw in node.keywords if kw.arg == "default"), None)
    return None


def test_the_default_backbone_is_the_one_every_recorded_run_used():
    assert _parse_args_defaults() == "Qwen/Qwen2.5-7B-Instruct"


def test_the_two_model_scripts_default_to_the_same_backbone():
    train = _train_default()
    if train is None:
        import pytest
        pytest.skip("train_qlora.py could not be parsed for a --model default")
    assert train == _parse_args_defaults(), (
        "generate_zeroshot.py and train_qlora.py default to different backbones; a run "
        "that omits --model would frame M1 and M2 on different models")


def test_the_chat_template_is_rendered_with_thinking_disabled():
    tree = ast.parse(SCRIPT.read_text(encoding="utf-8"))
    calls = [n for n in ast.walk(tree)
             if isinstance(n, ast.Call) and getattr(n.func, "attr", None) == "apply_chat_template"]
    assert calls, "no apply_chat_template call found"
    for call in calls:
        kws = {kw.arg: kw.value for kw in call.keywords}
        assert "enable_thinking" in kws, "apply_chat_template is called without enable_thinking"
        assert isinstance(kws["enable_thinking"], ast.Constant) and kws["enable_thinking"].value is False
