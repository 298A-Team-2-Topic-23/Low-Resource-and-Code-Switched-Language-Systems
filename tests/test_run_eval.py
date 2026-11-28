"""Tests for evaluation/run_eval.py (298-59).

The normalisation tests are run against two implementations: the lexicon-driven
normaliser the harness now uses, and a verbatim copy of the regex rules it
replaced. Each contract is expected to hold for the first and to fail for the
second -- that is the proof the fix changed behaviour, not just code.
"""

import importlib.util
import json
import sys
import re
import unicodedata
from pathlib import Path

import pytest

pytest.importorskip("sacrebleu")
import sacrebleu  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent


def _load_harness():
    spec = importlib.util.spec_from_file_location("run_eval", ROOT / "evaluation" / "run_eval.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


ev = _load_harness()

# The rules run_eval.py used before 298-59, copied unchanged.
_OLD_RULES = [
    (re.compile(r"(.)\1{2,}"), r"\1"),
    (re.compile(r"aa+"), "a"),
    (re.compile(r"ee+"), "i"),
    (re.compile(r"ii+"), "i"),
    (re.compile(r"oo+"), "u"),
    (re.compile(r"uu+"), "u"),
    (re.compile(r"n\b"), ""),
    (re.compile(r"h(?=[bcdfgjklmnpqrstvwxyz])"), ""),
    (re.compile(r"\s+"), " "),
]
_OLD_PUNCT = re.compile(r"[^\w\sऀ-ॿ]", re.UNICODE)


def old_normalise(text):
    t = unicodedata.normalize("NFC", text).lower()
    t = _OLD_PUNCT.sub(" ", t)
    for pat, rep in _OLD_RULES:
        t = pat.sub(rep, t)
    return t.strip()


# ------------------------------------------------------------- normalisation
def _collapses_every_group(norm):
    cov = ev.collapse_coverage(norm=norm)
    return cov["collapsed"] == cov["groups"]


def _catches_vowel_deletion(norm):
    pairs = [("nhi", "nahi"), ("kr", "kar"), ("gya", "gaya"), ("rha", "raha"), ("krna", "karna")]
    return all(norm(a) == norm(b) for a, b in pairs)


def _leaves_correct_words_alone(norm):
    # Correct words outside the lexicon, each damaged by the old n-at-word-end or
    # h-before-consonant rule (298-78). None has a long vowel, so the vowel-length
    # folding the new normaliser applies outside the lexicon leaves them intact.
    words = ["khyal", "sahna", "pahle", "bahna", "kahna", "rehna", "dhyan", "vyakhya"]
    return all(norm(w) == w for w in words)


@pytest.mark.parametrize("contract", [_collapses_every_group, _catches_vowel_deletion,
                                      _leaves_correct_words_alone])
def test_lexicon_normaliser_meets_the_contract(contract):
    assert contract(ev.normalise)


@pytest.mark.parametrize("contract", [_collapses_every_group, _catches_vowel_deletion,
                                      _leaves_correct_words_alone])
def test_old_regex_normaliser_fails_the_same_contract(contract):
    assert not contract(old_normalise)


def test_old_regex_collapsed_three_groups_and_the_lexicon_collapses_all():
    groups = ev.collapse_coverage()["groups"]
    assert groups == 72
    assert ev.collapse_coverage(norm=old_normalise)["collapsed"] == 3
    assert ev.collapse_coverage()["collapsed"] == groups


def test_out_of_lexicon_words_have_vowel_length_folded_and_nothing_else():
    # The variation human references show on words the lexicon does not list.
    assert ev.normalise("vikaas vibhaag poorv") == ev.normalise("vikas vibhag purv")
    assert ev.normalise("friend their") == "friend their"     # ie / ei are not length


def test_normalise_folds_case_punctuation_and_letter_runs_only():
    assert ev.normalise("Nahiiii!!  main  KR dunga.") == "nahi main kar dunga"
    assert ev.normalise("1000 rupay") == "1000 rupay"      # digit runs are not letter runs


# ---------------------------------------------------------- ROUGE-L and WER
def test_rouge_and_wer_see_spelling_differences():
    # The old tokeniser ran the spelling rules first, so nahin and nahi were
    # the same token and ROUGE-L / WER scored this pair as perfect.
    hyp, ref = ["wo nahin aaya"], ["wo nahi aaya"]
    assert ev.rouge_l(hyp, ref) < 1.0
    assert ev.wer(hyp, ref) == pytest.approx(1 / 3)


def test_rouge_and_wer_ignore_case_and_punctuation():
    assert ev.rouge_l(["Main ghar ja raha hoon."], ["main ghar ja raha hoon"]) == 1.0
    assert ev.wer(["Main ghar ja raha hoon."], ["main ghar ja raha hoon"]) == 0.0


# ----------------------------------------------------- additive statistics
HYPS = ["main aaj market ja raha hoon", "mujhe nhi pata", "kal milte hain", "report bhej do"]
REFS = ["main aaj market ja rha hoon", "mujhe nahi pata", "kal milenge", "please report bhej do"]


def test_summed_sentence_stats_reproduce_sacrebleu_corpus_scores():
    assert ev.chrf(HYPS, REFS) == pytest.approx(
        sacrebleu.corpus_chrf(HYPS, [REFS], word_order=2).score)
    assert ev.bleu(HYPS, REFS) == pytest.approx(sacrebleu.corpus_bleu(HYPS, [REFS]).score)


def test_normalised_chrf_forgives_lexicon_variants_only():
    assert ev.chrf(["mujhe nhi pata"], ["mujhe nahi pata"], normalised=True) == pytest.approx(100.0)
    assert ev.chrf(["mujhe nhi pata"], ["mujhe nahi pata"]) < 100.0


# -------------------------------------------------------------- bootstrap
def _stats(hyps, refs=REFS):
    return [ev.sentence_stats(hyps, refs)]


def test_bootstrap_ci_is_deterministic_and_brackets_the_score():
    stats = _stats(HYPS)
    lo, hi = ev.bootstrap_ci(stats, "chrf++", samples=200, seed=7)
    assert (lo, hi) == ev.bootstrap_ci(stats, "chrf++", samples=200, seed=7)
    assert lo <= ev.chrf(HYPS, REFS) <= hi


def test_paired_bootstrap_separates_a_better_system():
    good = _stats(REFS)                       # perfect output
    bad = _stats(["x y z"] * len(REFS))       # nothing right
    r = ev.paired_bootstrap(good, bad, "chrf++", samples=200, seed=7)
    assert r["diff"] > 0 and r["ci95"][0] > 0 and r["p"] < 0.05
    w = ev.paired_bootstrap(good, bad, "wer", samples=200, seed=7)
    assert w["diff"] < 0 and w["p"] < 0.05    # lower WER is better


def test_paired_bootstrap_of_a_system_against_itself_is_not_significant():
    stats = _stats(HYPS)
    r = ev.paired_bootstrap(stats, stats, "chrf++", samples=200, seed=7)
    assert r["diff"] == 0 and r["p"] == 1.0


def test_paired_bootstrap_refuses_different_item_counts():
    with pytest.raises(ValueError):
        ev.paired_bootstrap(_stats(HYPS), _stats(HYPS[:2], REFS[:2]), "chrf++", samples=10)


# ------------------------------------------------------------------ the audit
def test_audit_reports_full_collapse_and_no_corruption():
    spec = importlib.util.spec_from_file_location(
        "audit_normalisation", ROOT / "scripts" / "audit_normalisation.py")
    audit = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(audit)
    a = audit.audit()
    assert a["groups"]["before"]["lexicon_groups"] == 3
    assert a["groups"]["after"]["lexicon_groups"] == a["groups"]["after"]["of_lexicon"] == 72
    after = a["occurrences_top15"]["after"]
    assert after["non_canonical_mapped_to_canonical"] == after["non_canonical"]
    assert all(v["after"] == w for w, v in a["corruption_probes"].items())
    assert all(v["before"] != w for w, v in a["corruption_probes"].items())


# ------------------------------------------------------ decision rule (298-79)
def test_decision_rule_is_registered_before_results():
    rule = ev.DECISION_RULE
    assert rule["registered"] == "2026-11-11"
    assert (rule["metric"], rule["null_floor"], rule["alpha"], rule["success_gain"]) == \
        ("chrf++", 1.0, 0.05, 3.0)


def test_null_threshold_comes_from_m1_seed_spread_with_a_floor():
    assert ev.null_threshold(None) == 1.0
    assert ev.null_threshold(0.3) == 1.0          # 2 x 0.3 is below the floor
    assert ev.null_threshold(0.8) == 1.6          # noisy M1 raises the bar


@pytest.mark.parametrize("diff, ci, p, expected", [
    (2.0, (0.5, 3.5), 0.01, "improvement"),
    (2.0, (-0.5, 3.5), 0.08, "null"),           # interval spans zero
    (0.6, (0.2, 1.0), 0.001, "null"),           # significant but below the threshold
    (-2.0, (-3.5, -0.5), 0.99, "worse"),
])
def test_verdict_on_known_numbers(diff, ci, p, expected):
    assert ev.verdict(diff, ci, p, threshold=1.0) == expected


def test_success_bar_needs_seed_error_bars():
    assert ev.meets_success_bar({"mean": 40, "std": None}, {"mean": 30, "std": None}) is None
    assert ev.meets_success_bar({"mean": 40, "std": 1}, {"mean": 30, "std": 1}) is True
    assert ev.meets_success_bar({"mean": 34, "std": 2}, {"mean": 30, "std": 2}) is False


def _write_system(tmp_path, name, lines_per_seed):
    files = []
    for seed, lines in enumerate(lines_per_seed):
        path = tmp_path / f"{name}.s{seed}.txt"
        path.write_text("\n".join(lines) + "\n", encoding="utf-8")
        files.append(str(path))
    return name, files


LADDER_REFS = [f"main aaj {w} ke saath market ja raha hoon" for w in
               ("dost", "bhai", "papa", "mummy", "didi", "chacha", "nana", "dadi",
                "mama", "chachi", "bua", "mausi")] * 3


def test_identical_systems_are_never_called_different(tmp_path):
    hyps = [r.replace("raha", "rha") for r in LADDER_REFS]
    m1 = _write_system(tmp_path, "M1", [hyps] * 3)
    same = _write_system(tmp_path, "Same", [hyps] * 3)
    result = ev.compare_ladder([m1, same], LADDER_REFS, samples=200, seed=7)
    assert result["steps"][0]["verdict"] == "null"
    assert result["steps"][0]["diff"] == 0


def test_a_planted_difference_is_detected_and_deterministic(tmp_path):
    weak = [" ".join(r.split()[:3]) for r in LADDER_REFS]
    m1 = _write_system(tmp_path, "M1", [weak] * 3)
    m2 = _write_system(tmp_path, "M2", [LADDER_REFS] * 3)
    first = ev.compare_ladder([m1, m2], LADDER_REFS, samples=200, seed=7)
    again = ev.compare_ladder([m1, m2], LADDER_REFS, samples=200, seed=7)
    assert first["steps"][0]["verdict"] == "improvement"
    assert first["steps"] == again["steps"]          # a reported p-value reproduces exactly
    assert first["threshold_source"] == "M1 seed spread" or first["arms"][0]["std"] == 0


def test_compare_cli_prints_the_verdict(tmp_path):
    import subprocess
    ref = tmp_path / "ref.txt"
    ref.write_text("\n".join(LADDER_REFS) + "\n", encoding="utf-8")
    _write_system(tmp_path, "m1", [[" ".join(r.split()[:3]) for r in LADDER_REFS]] * 2)
    _write_system(tmp_path, "m2", [LADDER_REFS] * 2)
    out = subprocess.run([sys.executable, str(ROOT / "evaluation" / "run_eval.py"), "--ref", str(ref),
                          "--compare", f"M2={tmp_path}/m2.s*.txt", f"M1={tmp_path}/m1.s*.txt",
                          "--bootstrap", "200"], capture_output=True, text=True, check=True).stdout
    assert "| M2 vs M1 |" in out and "**improvement**" in out
    assert "decision rule registered 2026-11-11" in out


# --------------------------------------------------------------------------- TER
# TER was added for one reason: WER charges a reordered constituent as a run of
# substitutions, so it cannot tell "same words, wrong order" from "wrong words".
# Romanized Hinglish reorders constituents freely, so that distinction is not a
# nicety here. These tests pin the property that justifies the metric, rather than
# pinning a number sacreBLEU owns.

_TER_REF = ["Please submit your assignment Friday tak"]
_TER_REORDERED = ["Friday tak submit your assignment please"]
_TER_WRONG = ["Please deliver your homework Monday mein"]


def test_wer_cannot_separate_reordering_from_error_but_ter_can():
    reordered_wer, wrong_wer = ev.wer(_TER_REORDERED, _TER_REF), ev.wer(_TER_WRONG, _TER_REF)
    assert reordered_wer == wrong_wer, (
        "this test's premise is that WER ties these two; if sacreBLEU or the "
        "tokeniser changed so that it no longer does, TER's justification needs rewriting")
    assert ev.ter(_TER_REORDERED, _TER_REF) < ev.ter(_TER_WRONG, _TER_REF)


def test_ter_is_zero_for_an_exact_match_and_positive_otherwise():
    assert ev.ter(_TER_REF, _TER_REF) == 0.0
    assert ev.ter(_TER_WRONG, _TER_REF) > 0.0


def test_ter_statistics_are_additive():
    """The paired bootstrap resamples per-sentence statistics, so they must sum."""
    hyps, refs = _TER_REORDERED + _TER_WRONG, _TER_REF * 2
    stats = ev.sentence_stats(hyps, refs)
    assert len(stats["ter"]) == 2
    assert ev.score_from_stats("ter", stats["ter"]) == pytest.approx(ev.ter(hyps, refs))


def test_ter_takes_the_best_of_several_references():
    refs = [[_TER_WRONG[0], _TER_REF[0]]]
    assert ev.ter(_TER_REF, refs) == 0.0


def test_score_all_reports_ter():
    scores = ev.score_all(_TER_REORDERED, _TER_REF)
    assert "ter" in scores and scores["ter"] > 0


def test_bootstrap_knows_ter_is_lower_is_better():
    """A lower TER must read as a win, the way it does for WER."""
    assert "ter" in ev.LOWER_IS_BETTER and "wer" in ev.LOWER_IS_BETTER
    better = [ev.sentence_stats(_TER_REORDERED * 4, _TER_REF * 4)]
    worse = [ev.sentence_stats(_TER_WRONG * 4, _TER_REF * 4)]
    good = ev.paired_bootstrap(better, worse, "ter", samples=200, seed=7)
    bad = ev.paired_bootstrap(worse, better, "ter", samples=200, seed=7)
    assert good["diff"] < 0 < bad["diff"]
    assert good["p"] < 0.05 < bad["p"]


def test_report_still_prints_rows_recorded_before_ter_existed(tmp_path, capsys):
    """results.jsonl holds rows with no TER; the report must not crash on them."""
    old = {"system": "M2 (pre-TER)", "n_seeds": 3, "cs_penalty": None,
           "metrics": {k: {"mean": 1.0, "std": 0.1, "ci95": [0.9, 1.1]}
                       for k in ("chrf++", "chrf++_norm", "bleu", "rouge_l", "wer")}}
    path = tmp_path / "results.jsonl"
    path.write_text(json.dumps(old) + "\n", encoding="utf-8")
    ev.print_report(path)
    out = capsys.readouterr().out
    assert "M2 (pre-TER)" in out and "ter" in out


# ------------------------------------------------- the do-nothing floor [298-74]
#
# A results table without an anchor is a ranking of nothing in particular. On
# HinGE it is worse than that: the references are code-mixed and keep long English
# spans, so returning the English source untouched scores well on chrF++. These
# tests pin the anchors, and pin the fact itself, because a number that surprising
# must not be allowed to quietly stop being true.

HINGE_REFS = ROOT / "data" / "sft" / "hinge" / "test_references.jsonl"


def _hinge():
    if not HINGE_REFS.exists():
        pytest.skip("HinGE references are not fetched in this checkout")
    sets = ev.read_reference_sets(HINGE_REFS)
    return ev.read_reference_sources(HINGE_REFS), sets


def test_the_floor_is_the_english_source_scored_like_any_system():
    sources = ["the cat sat", "it rained all day"]
    sets = [["the cat baith gaya"], ["din bhar baarish hui"]]
    a = ev.anchors(sources, sets)
    assert a["floor"]["metrics"] == ev.score_all(sources, sets)
    assert a["floor"]["n_lines"] == 2


def test_a_single_reference_corpus_yields_no_human_ceiling():
    """Reference #1 can only be judged against a second reference for the same
    source. Where there is none, the ceiling is absent, not faked."""
    a = ev.anchors(["a", "b"], [["x"], ["y"]])
    assert "human_ceiling" not in a and "floor" in a


def test_the_human_ceiling_is_held_out_not_scored_against_itself():
    sources = ["the cat sat"] * 4
    sets = [["billi baith gayi", "cat baith gayi"]] * 4
    a = ev.anchors(sources, sets)
    assert a["human_ceiling"]["metrics"]["chrf++"] < 99.0, (
        "a ceiling of ~100 means reference #1 was scored against the set containing it")


def test_on_hinge_doing_nothing_outscores_a_human_translator():
    """The finding this whole anchor machinery exists to report.

    Untouched English beats a human Hinglish translation by roughly 20 chrF++ on
    HinGE's multi-reference sources. So chrF++ here ranks English retention, not
    translation quality, and no system ranking may be read from it alone. If this
    assertion ever fails the corpus, the references or the metric have changed,
    and every chrF++ claim in the report has to be revisited -- which is exactly
    the notification this test exists to give.
    """
    sources, sets = _hinge()
    a = ev.anchors(sources, sets)
    human = a["human_ceiling"]["metrics"]["chrf++"]
    english = a["floor_on_ceiling_subset"]["metrics"]["chrf++"]
    assert english > human + 10, (
        f"English {english:.2f} vs human {human:.2f}: the inversion has changed; "
        "re-read every chrF++ number in the report before trusting it")


def test_on_hinge_the_committed_m2_run_is_below_the_floor():
    hyp = ROOT / "results" / "m2.s42.test.txt"
    if not hyp.exists():
        pytest.skip("M2 outputs are not in this checkout")
    sources, sets = _hinge()
    m2 = ev.score_all(ev.read_lines(hyp), sets)["chrf++"]
    floor = ev.anchors(sources, sets)["floor"]["metrics"]["chrf++"]
    assert m2 < floor, "M2 has risen above the do-nothing floor -- update §6 and this test"


def test_report_flags_a_system_below_the_floor(tmp_path, capsys):
    row = {"system": "Copier", "n_seeds": 1, "cs_penalty": None,
           "metrics": {k: {"mean": 10.0, "std": 0.0} for k in
                       ("chrf++", "chrf++_norm", "bleu", "rouge_l", "wer", "ter")},
           "anchors": {"floor": {"n_lines": 2,
                                 "metrics": {"chrf++": 50.0, "chrf++_norm": 50.0,
                                             "bleu": 1.0, "rouge_l": 0.1,
                                             "wer": 0.1, "ter": 1.0}}}}
    path = tmp_path / "results.jsonl"
    path.write_text(json.dumps(row) + "\n", encoding="utf-8")
    ev.print_report(path)
    out = capsys.readouterr().out
    assert "FLOOR" in out
    assert "below floor" in out


def test_report_without_anchors_says_the_table_cannot_be_ranked(tmp_path, capsys):
    row = {"system": "Old row", "n_seeds": 3, "cs_penalty": None,
           "metrics": {"chrf++": {"mean": 50.0, "std": 1.0}}}
    path = tmp_path / "results.jsonl"
    path.write_text(json.dumps(row) + "\n", encoding="utf-8")
    ev.print_report(path)
    assert "No anchors recorded" in capsys.readouterr().out
