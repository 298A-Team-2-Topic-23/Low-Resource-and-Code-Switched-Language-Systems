#!/usr/bin/env python3
"""
Evaluation harness for English -> Romanized Hinglish generation.
One command, all metrics, multi-seed aware.

Metrics
-------
  chrF++_hi           PRIMARY, registered 2026-12-01. chrF++ over what the system
                      had to produce: every token the pair's own tagger marks as
                      retained from the English source, or as punctuation, is
                      removed from hypothesis and references before scoring. The
                      English source submitted unchanged scores 0 by construction.
                      Needs --ref-jsonl, which carries the sources.
  chrF++_hi (norm.)   same, after the spelling normalisation below
  chrF++              the 2026-11-11 primary, kept for continuity (character
                      n-grams + word bigrams). On HinGE it ranks English retention:
                      untouched English scores 62.15, a human translator 33.90
                      (results/tokenizer_study_20261201T102501Z).
  chrF++ (normalised) same, after mapping every spelling variant in
                      analysis/spelling_variants.tsv to its group label. The
                      gap against case- and punctuation-folded chrF++ is the
                      spelling gap: how much of the "error" is orthographic
                      noise rather than meaning.
  BLEU                reported for comparability; unreliable here by design
  ROUGE-L             reported to compare against Gahoi et al. (2022), Table 2
  WER                 same reason
  TER                 edit distance with shifts, so a reordered chunk is charged once
                      rather than as a run of substitutions. Hinglish reorders
                      constituents freely, which is exactly what WER cannot
                      distinguish from being wrong. Lower is better

Usage
-----
  # single run
  python run_eval.py --hyp out/model1.txt --ref data/test.hinglish.txt \\
      --system "Model 1 zero-shot"

  # multi-seed: pass several hypothesis files, get mean +/- std
  python run_eval.py --hyp out/m2.s1.txt out/m2.s2.txt out/m2.s3.txt \\
      --ref data/test.hinglish.txt --system "Model 2 QLoRA"

  # code-switching penalty: score the same sources against a monolingual
  # reference as well, and report the gap
  python run_eval.py --hyp out/m2.hinglish.txt --ref data/test.hinglish.txt \\
      --mono-hyp out/m2.hindi.txt --mono-ref data/test.hindi.txt \\
      --system "Model 2 QLoRA"

  # baseline reproduction check against the published numbers
  python run_eval.py --hyp out/gahoi_repro.txt --ref data/mixmt.test.ref.txt \\
      --system "Gahoi et al. repro" --check-baseline

  # paired bootstrap significance against another system (same refs)
  python run_eval.py --hyp out/m2.s*.txt --ref data/test.hinglish.txt \\
      --system "Model 2 QLoRA" --vs-hyp out/m1.s*.txt --vs-system "Model 1"

  # the pre-registered decision: one rung against another, or the whole ladder
  python run_eval.py --ref data/test.hinglish.txt \\
      --compare "M2=out/m2.s*.txt" "M1=out/m1.s*.txt"
  python run_eval.py --ref data/test.hinglish.txt --ladder "M1=out/m1.s*.txt" \\
      "M2=out/m2.s*.txt" "ControlA=out/ca.s*.txt" "M3=out/m3.s*.txt"

  # append every run to one results file, then print the report table
  python run_eval.py ... --out results/results.jsonl
  python run_eval.py --report results/results.jsonl

Input format: one sentence per line, hypotheses and references aligned.

Every metric is reported as mean +/- std over seeds plus a 95% confidence
interval from a 1,000-sample bootstrap over test items (--bootstrap N; 0 turns
it off). ROUGE-L and WER are computed on case- and punctuation-folded tokens
with spelling left alone, so they see the same words the published baseline
was scored on.
"""
import argparse
import glob
import json
import random
import re
import statistics
import sys
import unicodedata
from datetime import datetime, timezone
from pathlib import Path

try:
    from sacrebleu.metrics import BLEU, CHRF, TER
except ImportError:
    sys.exit("pip install sacrebleu")

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT / "src") not in sys.path:
    sys.path.insert(0, str(REPO_ROOT / "src"))
from lrcs.lexicon import DEFAULT_LEXICON, form_index, load_variant_groups  # noqa: E402
from lrcs.data.clean import hindi_markers, tag_tokens  # noqa: E402

# Published reference point: Gahoi et al. (2022), Table 2, MixMT Subtask-1.
PUBLISHED_BASELINE = {"rouge_l": 0.617, "wer": 0.633, "tolerance": 0.01}

# ---------------------------------------------------------------- normalisation
# Romanised Hindi has no standard orthography: nahi / nhi / nahin / nahii are one
# word. Normalisation maps every surface form in the team's spelling-variant
# lexicon (analysis/spelling_variants.tsv, loaded by lrcs.lexicon -- the same
# file the pipeline tags with and the fertility analysis measures) to its group
# label, so the normalised score forgives exactly the variation we have
# evidence for. A token outside the lexicon has its vowel length folded
# (aa -> a, ee/ii -> i, oo/uu -> u), the one variation human writers show on words
# the lexicon does not list (vikaas / vikas, vibhaag / vibhag); nothing else about
# it changes. Folding also merges the odd English pair (book, buk) -- a small
# over-credit, applied to hypothesis and reference alike.
#
# This replaced a set of regex rules (298-59, 298-78). They fully collapsed 3 of
# the 72 groups, missed vowel deletion (nhi, kr, gya), and corrupted correct
# words: n-at-word-end and h-before-consonant turned khyal into kyal, sahna into
# sana and dhyan into dya. Their vowel-length rules were the sound part and are
# kept, for out-of-lexicon tokens only. reports/normalisation_audit.md measures
# the change.
#
# NOTE: used for the normalised metric ONLY. Never normalise training data or
# the gold references themselves -- the variance is the phenomenon we study.
_PUNCT = re.compile(r"[^\w\sऀ-ॿ]", re.UNICODE)
_LETTER_RUN = re.compile(r"([^\W\d_])\1{2,}", re.UNICODE)   # bhaiiii -> bhai, not 1000 -> 10
_VOWEL_LENGTH = [(re.compile(r"aa+"), "a"), (re.compile(r"ee+|ii+"), "i"),
                 (re.compile(r"oo+|uu+"), "u")]


def fold(text: str) -> str:
    """Case, punctuation and whitespace only. Spelling is untouched."""
    t = unicodedata.normalize("NFC", text).lower()
    return " ".join(_PUNCT.sub(" ", t).split())


def load_lexicon_index(path=DEFAULT_LEXICON):
    groups = load_variant_groups(path)
    return groups, form_index(groups)


_GROUPS, _INDEX = load_lexicon_index()


def fold_vowel_length(token: str) -> str:
    for pat, rep in _VOWEL_LENGTH:
        token = pat.sub(rep, token)
    return token


def _normalise_token(tok, index):
    if tok in index:
        return index[tok]
    short = fold_vowel_length(tok)
    return index.get(short, short)


def normalise(text: str, index=None) -> str:
    """fold(), then letter runs of three or more cut to one, then every lexicon
    form replaced by its group label; any other token has its vowel length folded."""
    index = _INDEX if index is None else index
    t = _LETTER_RUN.sub(r"\1", fold(text))
    return " ".join(_normalise_token(tok, index) for tok in t.split())


def collapse_coverage(groups=None, norm=None):
    """How many lexicon groups the normaliser maps to a single form.

    Reported before any normalised figure, so a near-inert normaliser cannot
    pass for a working one."""
    groups = _GROUPS if groups is None else groups
    norm = normalise if norm is None else norm
    collapsed = [g for g, forms in groups.items() if len({norm(f) for f in forms}) == 1]
    return {"collapsed": len(collapsed), "groups": len(groups)}


def tokenise(text: str):
    """Tokens for ROUGE-L and WER: folded, spelling left alone."""
    return fold(text).split()


# ------------------------------------------------------------ retention masking
# On HinGE's test split, untouched English scores 62.15 chrF++ against the Hinglish
# references, every zero-shot backbone 33.7-53.9, the committed M2 51.68 and a human
# translator 33.90 (results/tokenizer_study_20261201T102501Z/out/scores.json). The
# references keep long English spans, so character overlap rewards leaving the
# English alone, and the system that translated most like a human scored lowest.
#
# chrF++_hi removes, from hypothesis and references alike, every token that the
# pair's own tagger (lrcs.data.clean.tag_tokens, against the English source) marks
# as retained from the source (lang1), as a Hindi word that is also in the source
# (ambiguous), or as punctuation / digits (other). What is left -- Hindi words,
# named entities, anything outside the tagger's lists -- is what the system had to
# produce, and that is what gets scored. The English source submitted unchanged is
# therefore 0 by construction. The tagger is the one that already scores CMI, so
# the mask is auditable with code the project had before this metric existed.
#
# Registered 2026-12-01 (reports/metric_registration_2026-12-01.md), after the
# study above and before any system was scored on it. Its validity rule lives in
# PRIMARY_METRIC below and is applied by anchors().
MASKED_TAGS = frozenset({"lang1", "ambiguous", "other"})
_MARKERS = None


def markers():
    global _MARKERS
    if _MARKERS is None:
        _MARKERS = hindi_markers(load_variant_groups())
    return _MARKERS


def remainder(text, source, mk=None):
    """The tokens of `text` not retained from `source`, space-joined, in order."""
    mk = markers() if mk is None else mk
    return " ".join(tok for tok, tag in tag_tokens(text, source, mk) if tag not in MASKED_TAGS)


# ---------------------------------------------------------------------- metrics
# Each metric is computed from per-sentence statistics that add up to the
# corpus score. Scoring a bootstrap sample is then a sum over resampled
# indices, not a fresh pass over the text, so 1,000 samples take seconds.
_CHRF = CHRF(word_order=2)          # word_order=2 is what the ++ means
_BLEU = BLEU()
# TER is edit distance with shifts, so a chunk moved rather than retyped is charged
# once. Romanized Hinglish reorders constituents freely against an English source
# ("Friday tak submit karo" / "submit karo Friday tak"), and WER charges that
# reordering as a full substitution run. TER is the metric that separates "wrong
# words" from "same words, different order"; the two reported together say which.
# Lower is better, which the bootstrap sign has to know about.
_TER = TER()
LOWER_IS_BETTER = frozenset({"wer", "ter"})


def ref_streams(refs):
    """Normalise a reference argument into sacreBLEU's list-of-streams form.

    Accepts either one reference per hypothesis (`["a", "b"]`) or a reference
    *set* per hypothesis (`[["a1", "a2"], ["b1"]]`). Ragged sets are padded with
    None, which sacreBLEU 2.x treats as "this stream has no reference here" --
    verified to give the same score as repeat-padding, without inventing a
    duplicate reference that would skew the n-gram counts.

    Section 4.4 commits to scoring each source once against all of its
    references, because HinGE's test split holds 468 records over only 197
    sources and scoring per reference counts a five-reference source five times.
    It also records that this harness could not yet do it. This closes that gap.
    """
    if not refs:
        return [[]]
    if isinstance(refs[0], (list, tuple)):
        width = max(len(r) for r in refs)
        if width == 0:
            raise ValueError("every reference set is empty")
        return [[(r[i] if i < len(r) else None) for r in refs] for i in range(width)]
    return [list(refs)]


def _map_streams(fn, streams):
    """Apply a text transform across reference streams, preserving None."""
    return [[None if r is None else fn(r) for r in stream] for stream in streams]


def _sacre_stats(metric, hyps, refs):
    """`refs` is always per-hypothesis: a string, or a list of alternatives."""
    return [list(map(float, s))
            for s in metric._extract_corpus_statistics(hyps, ref_streams(refs))]


def _as_sets(refs):
    """Per-hypothesis reference lists, whether one reference was given or many."""
    if refs and isinstance(refs[0], (list, tuple)):
        return [list(r) for r in refs]
    return [[r] for r in refs]


_CHRF_STAT_LEN = len(_sacre_stats(_CHRF, ["a b"], [["a c"]])[0])


def _masked_chrf_stats(hyp_rems, ref_rem_sets):
    """Per-sentence chrF++ statistics over already-masked strings.

    A reference whose remainder is empty is dropped from its set: the human kept
    that reference entirely in English, so it has nothing to score against.
    A sentence whose every reference is empty contributes a zero vector -- nothing
    -- rather than a 0 or a 100 that would be an artefact of empty strings. The
    count of such sentences is reported by hi_coverage().
    """
    out = []
    for h, rems in zip(hyp_rems, ref_rem_sets):
        live = [r for r in rems if r]
        if not live:
            out.append([0.0] * _CHRF_STAT_LEN)
            continue
        out.extend(_sacre_stats(_CHRF, [h], [live]))
    return out


def hi_stats(hyps, sources, refs, normalised=False):
    """chrF++_hi statistics: mask against each pair's source, then (optionally) normalise.

    The mask is decided on the surface forms, so the raw and normalised variants keep
    exactly the same tokens and differ only in spelling.
    """
    sets = _as_sets(refs)
    if len(sources) != len(sets):
        raise ValueError(f"{len(sources)} sources for {len(sets)} reference sets")
    mk = markers()
    hyp_rems = [remainder(h, s, mk) for h, s in zip(hyps, sources)]
    ref_rems = [[remainder(r, s, mk) for r in rs] for rs, s in zip(sets, sources)]
    if normalised:
        hyp_rems = [normalise(h) for h in hyp_rems]
        ref_rems = [[normalise(r) for r in rs] for rs in ref_rems]
    return _masked_chrf_stats(hyp_rems, ref_rems)


def hi_coverage(sources, refs):
    """How many sources have at least one reference with material left after masking."""
    sets = _as_sets(refs)
    mk = markers()
    scorable = sum(1 for rs, s in zip(sets, sources) if any(remainder(r, s, mk) for r in rs))
    return {"n_sources": len(sets), "n_scorable": scorable}


def _best_ref(hyp, candidates, score, prefer_high=True):
    """The reference this hypothesis scores best against.

    Section 4.4: "ROUGE-L and WER take the best-matching reference for each
    source." Those two metrics have no multi-reference formulation the way
    sacreBLEU's chrF++ and BLEU do, so the committed method is an oracle choice
    over the reference set.
    """
    usable = [c for c in candidates if c]
    if not usable:
        return ""
    key = (lambda r: score(hyp, r)) if prefer_high else (lambda r: -score(hyp, r))
    return max(usable, key=key)


def _lcs(a, b):
    """Length of the longest common subsequence. O(len(a) * len(b))."""
    if not a or not b:
        return 0
    prev = [0] * (len(b) + 1)
    for x in a:
        cur = [0]
        for j, y in enumerate(b):
            cur.append(prev[j] + 1 if x == y else max(cur[j], prev[j + 1]))
        prev = cur
    return prev[-1]


def _rouge_l_sentence(h, r):
    ht, rt = tokenise(h), tokenise(r)
    if not ht or not rt:
        return 0.0
    l = _lcs(ht, rt)
    if l == 0:
        return 0.0
    p, rec = l / len(ht), l / len(rt)
    return 2 * p * rec / (p + rec)


def _edit_distance(a, b):
    if not a:
        return len(b)
    prev = list(range(len(b) + 1))
    for i, x in enumerate(a, 1):
        cur = [i]
        for j, y in enumerate(b, 1):
            cur.append(min(prev[j] + 1, cur[j - 1] + 1, prev[j - 1] + (x != y)))
        prev = cur
    return prev[-1]


def sentence_stats(hyps, refs, sources=None):
    """metric -> one additive statistics vector per sentence.

    `refs` is per-hypothesis and may be a single string or a list of
    alternatives. chrF++ and BLEU use sacreBLEU's multi-reference mode; ROUGE-L
    and WER take the best-matching reference. Both behaviours are what section
    4.4 committed to before any result existed.

    `sources` (the English, one per hypothesis) switches on the primary metric,
    chrF++_hi, which needs them to decide what was retained. Without sources the
    primary is absent from the result rather than approximated.
    """
    sets = _as_sets(refs)
    out = {}
    if sources is not None:
        out["chrf++_hi"] = hi_stats(hyps, sources, sets)
        out["chrf++_hi_norm"] = hi_stats(hyps, sources, sets, normalised=True)
    norm_h = [normalise(h) for h in hyps]
    fold_h = [fold(h) for h in hyps]
    norm_sets = [[normalise(r) for r in s] for s in sets]
    fold_sets = [[fold(r) for r in s] for s in sets]

    rouge, wer_stats = [], []
    for h, s in zip(hyps, sets):
        r = _best_ref(h, s, _rouge_l_sentence)
        rouge.append([_rouge_l_sentence(h, r), 1.0])
        # WER's best reference is the one with the lowest error rate, which is
        # not always the one ROUGE-L prefers, so it is chosen separately.
        rw = _best_ref(h, s, lambda a, b: -(
            _edit_distance(tokenise(a), tokenise(b)) / max(len(tokenise(b)), 1)))
        wer_stats.append([float(_edit_distance(tokenise(h), tokenise(rw))),
                          float(len(tokenise(rw)))])

    out.update({
        "chrf++": _sacre_stats(_CHRF, hyps, sets),
        "chrf++_norm": _sacre_stats(_CHRF, norm_h, norm_sets),
        "chrf++_fold": _sacre_stats(_CHRF, fold_h, fold_sets),
        "bleu": _sacre_stats(_BLEU, hyps, sets),
        "rouge_l": rouge,
        "wer": wer_stats,
        "ter": _sacre_stats(_TER, hyps, sets),
    })
    return out


def score_from_stats(metric, stats):
    """Corpus score from summed per-sentence statistics."""
    total = [sum(col) for col in zip(*stats)] if stats else []
    if metric.startswith("chrf"):
        return _CHRF._compute_score_from_stats(total).score
    if metric == "bleu":
        return _BLEU._compute_score_from_stats(total).score
    if metric == "rouge_l":     # mean of sentence F1, on the 0-1 scale of Gahoi et al.
        return total[0] / max(total[1], 1)
    if metric == "wer":         # total edits / total reference words, 0-1
        return total[0] / max(total[1], 1)
    if metric == "ter":         # sacreBLEU reports TER on 0-100, like chrF++
        return _TER._compute_score_from_stats(total).score
    raise KeyError(metric)


ROUNDING = {"chrf++_hi": 3, "chrf++_hi_norm": 3, "chrf++": 3, "chrf++_norm": 3,
            "chrf++_fold": 3, "bleu": 3, "rouge_l": 4, "wer": 4, "ter": 3}


def score_all(hyps, refs, stats=None, sources=None):
    stats = sentence_stats(hyps, refs, sources) if stats is None else stats
    return {k: round(score_from_stats(k, v), ROUNDING[k]) for k, v in stats.items()}


def chrf(hyps, refs, normalised=False):
    if normalised:
        hyps = [normalise(h) for h in hyps]
        refs = [[normalise(r) for r in s] for s in _as_sets(refs)]
    return score_from_stats("chrf++", _sacre_stats(_CHRF, hyps, refs))


def bleu(hyps, refs):
    return score_from_stats("bleu", _sacre_stats(_BLEU, hyps, refs))


def rouge_l(hyps, refs):
    """Corpus ROUGE-L F1, computed per sentence and averaged (0-1 scale)."""
    return score_from_stats("rouge_l", sentence_stats(hyps, refs)["rouge_l"])


def ter(hyps, refs):
    """Corpus TER on sacreBLEU's 0-100 scale. Lower is better."""
    return score_from_stats("ter", _sacre_stats(_TER, hyps, _as_sets(refs)))


def wer(hyps, refs):
    """Corpus Word Error Rate: total edits / total reference words. 0-1 scale."""
    return score_from_stats("wer", sentence_stats(hyps, refs)["wer"])


# -------------------------------------------------------------------- bootstrap
def _percentile(sorted_vals, q):
    """Linear-interpolated percentile of an already sorted list."""
    pos = (len(sorted_vals) - 1) * q
    lo = int(pos)
    hi = min(lo + 1, len(sorted_vals) - 1)
    return sorted_vals[lo] + (sorted_vals[hi] - sorted_vals[lo]) * (pos - lo)


def _resample_means(per_seed_stats, metric, samples, seed):
    """Seed-mean of the metric on each bootstrap sample. One set of resampled
    item indices is shared by every seed (and by both systems in a paired
    comparison), so the variation measured is over test items only."""
    n = len(per_seed_stats[0][metric])
    rng = random.Random(seed)
    out = []
    for _ in range(samples):
        idx = [rng.randrange(n) for _ in range(n)]
        vals = [score_from_stats(metric, [s[metric][i] for i in idx]) for s in per_seed_stats]
        out.append(statistics.mean(vals))
    return out


def bootstrap_ci(per_seed_stats, metric, samples=1000, seed=12345, level=0.95):
    """Percentile bootstrap CI for the seed-mean of one metric."""
    vals = sorted(_resample_means(per_seed_stats, metric, samples, seed))
    a = (1 - level) / 2
    return _percentile(vals, a), _percentile(vals, 1 - a)


def paired_bootstrap(stats_a, stats_b, metric, samples=1000, seed=12345, level=0.95):
    """System A minus system B on the same resampled items.

    Returns the observed difference, its CI, and the share of samples in which
    A does not beat B (a one-sided p-value; lower is better for WER, so the
    sign is flipped there)."""
    if len(stats_a[0][metric]) != len(stats_b[0][metric]):
        raise ValueError("paired bootstrap needs both systems scored on the same items")
    a = _resample_means(stats_a, metric, samples, seed)
    b = _resample_means(stats_b, metric, samples, seed)
    sign = -1 if metric in LOWER_IS_BETTER else 1
    diffs = sorted(x - y for x, y in zip(a, b))
    observed = (statistics.mean(score_from_stats(metric, s[metric]) for s in stats_a)
                - statistics.mean(score_from_stats(metric, s[metric]) for s in stats_b))
    p = sum(1 for d in diffs if sign * d <= 0) / samples
    lv = (1 - level) / 2
    return {"diff": observed, "ci95": (_percentile(diffs, lv), _percentile(diffs, 1 - lv)), "p": p}


# -------------------------------------------------------------- decision rule
# Pre-registered 11 November 2026 (298-79), before any real result existed:
# docs/workbook2/section_4_4.md, 4.4.6. Do not change it after results exist.
#
# A rung counts as an improvement over the rung below only if all three hold:
#   * its mean primary-metric gain is at least the null threshold,
#     max(1.0 chrF++, 2 x M1's seed standard deviation). 1.0 is AI-2's
#     null-result line from Workbook 1; the seed term stops a gain smaller than
#     run-to-run noise from counting, and comes from M1, never from the rung
#     being judged;
#   * the 95% paired-bootstrap interval of the gain excludes zero;
#   * the one-sided paired-bootstrap p-value is below 0.05.
# Worse is the mirror image. Anything else is a null result.
# AI-1's success bar is reported beside it: a gain of 3.0 or more with
# non-overlapping seed error bars (mean +/- std).
#
# The METRIC the rule is applied to changed once, on 2026-12-01, after the tokenizer
# root-cause study showed chrF++ ranking English retention on this corpus (see the
# retention-masking note above). The thresholds, alpha and bootstrap did not change.
# The old metric is still computed and reported beside the new one; the H1/H2
# verdicts of the study that prompted the change stand as computed on chrF++ and
# are not re-judged. A metric that replaces another has to say when it would be
# rejected too, so it carries a validity rule that anchors() applies to every
# --ref-jsonl run before a system is read against it.
PRIMARY_METRIC = {
    "metric": "chrf++_hi",
    "registered": "2026-12-01",
    "supersedes": {"metric": "chrf++", "registered": "2026-11-11", "retired": "2026-12-01"},
    "evidence": "results/tokenizer_study_20261201T102501Z/out/scores.json",
    "why": ("on HinGE's test split untouched English scores 62.15 chrF++, every zero-shot "
            "backbone 33.7-53.9, the committed M2 51.68 and a human translator 33.90: "
            "chrF++ ranked English retention, not translation"),
    "definition": ("chrF++ (char order 6, word order 2, beta 2, sacreBLEU multi-reference) "
                   "over the tokens of hypothesis and references that lrcs.data.clean.tag_tokens, "
                   "run against the pair's English source, does not tag lang1, ambiguous or "
                   "other. A reference with nothing left is dropped from its set; a source "
                   "with no reference left contributes nothing"),
    "floor_by_construction": 0.0,
    "validity": {
        "test": ("SHUFFLE = reference #1 of each multi-reference source, scored against the "
                 "held-out references of the NEXT source in the subset: a human translation "
                 "of the wrong sentence. CEILING = the same reference #1 against its own "
                 "held-out references"),
        "accepted_if": "CEILING > SHUFFLE on chrf++_hi",
        "rejected_if": ("CEILING <= SHUFFLE: the metric cannot tell a translation from an "
                        "unrelated sentence in the same language, so it measures Hindi-ness, "
                        "not content, and no system may be ranked on it"),
    },
    "record": "reports/metric_registration_2026-12-01.md",
}

DECISION_RULE = {"registered": "2026-11-11", "metric": PRIMARY_METRIC["metric"],
                 "metric_registered": PRIMARY_METRIC["registered"], "null_floor": 1.0,
                 "seed_std_multiplier": 2.0, "alpha": 0.05, "success_gain": 3.0,
                 "bootstrap_samples": 1000, "bootstrap_seed": 12345}


def null_threshold(m1_seed_std=None, rule=DECISION_RULE):
    if not m1_seed_std:
        return rule["null_floor"]
    return max(rule["null_floor"], rule["seed_std_multiplier"] * m1_seed_std)


def verdict(diff, ci, p, threshold, rule=DECISION_RULE):
    """'improvement', 'worse' or 'null' for a gain of system A over system B."""
    if diff >= threshold and ci[0] > 0 and p < rule["alpha"]:
        return "improvement"
    if diff <= -threshold and ci[1] < 0 and (1 - p) < rule["alpha"]:
        return "worse"
    return "null"


def meets_success_bar(arm_a, arm_b, rule=DECISION_RULE):
    """AI-1: gain >= 3.0 and the seed error bars do not overlap. None when either
    arm has a single seed, because then there are no error bars to compare."""
    if arm_a["std"] is None or arm_b["std"] is None:
        return None
    gain = arm_a["mean"] - arm_b["mean"]
    return gain >= rule["success_gain"] and arm_a["mean"] - arm_a["std"] > arm_b["mean"] + arm_b["std"]


def parse_system(spec):
    """'Name=glob' or 'glob', or comma-separated files. Returns (name, files)."""
    name, _, pattern = spec.rpartition("=")
    files = []
    for part in pattern.split(","):
        found = sorted(glob.glob(part))
        files.extend(found or ([part] if Path(part).exists() else []))
    if not files:
        sys.exit(f"no hypothesis files match {pattern!r}")
    return (name or Path(files[0]).stem), files


def compare_ladder(systems, refs, samples=1000, seed=12345, rule=DECISION_RULE, sources=None):
    """Judge each rung against the rung below it under the decision rule.

    systems: [(name, hyp_files)] in ladder order, lowest first. The null
    threshold uses the seed spread of the rung named M1 if there is one.
    `sources` are the English sentences, which the registered primary needs."""
    metric = rule["metric"]
    arms = []
    for name, files in systems:
        stats, scores = score_files(files, refs, sources)
        if metric not in scores[0]:
            sys.exit(f"the registered primary metric {metric} needs the English sources: "
                     "score with --ref-jsonl, not --ref")
        mean, std = agg([s[metric] for s in scores])
        lo, hi = bootstrap_ci(stats, metric, samples, seed)
        arms.append({"name": name, "files": files, "seeds": len(files), "mean": mean, "std": std,
                     "ci95": [round(lo, 3), round(hi, 3)], "_stats": stats})
    m1 = next((a for a in arms if a["name"].upper() == "M1"), None)
    threshold = null_threshold(m1["std"] if m1 else None, rule)
    steps = []
    for lower, upper in zip(arms, arms[1:]):
        r = paired_bootstrap(upper["_stats"], lower["_stats"], metric, samples, seed)
        steps.append({"system": upper["name"], "vs": lower["name"], "diff": round(r["diff"], 3),
                      "ci95": [round(x, 3) for x in r["ci95"]], "p": round(r["p"], 4),
                      "verdict": verdict(r["diff"], r["ci95"], r["p"], threshold, rule),
                      "ai1_success": meets_success_bar(upper, lower, rule)})
    for a in arms:
        del a["_stats"]
    return {"rule": rule, "metric": metric, "null_threshold": round(threshold, 3),
            "threshold_source": "M1 seed spread" if m1 and m1["std"] else "floor (no multi-seed M1)",
            "arms": arms, "steps": steps}


_SUCCESS_LABEL = {True: "met", False: "not met", None: "n/a: needs 2+ seeds per arm"}


def print_ladder(result):
    r = result["rule"]
    print(f"\ndecision rule registered {r['registered']}: {r['metric']} (metric registered "
          f"{r.get('metric_registered', r['registered'])}), null threshold "
          f"{result['null_threshold']:.3f} ({result['threshold_source']}), alpha {r['alpha']}, "
          f"{r['bootstrap_samples']}-sample paired bootstrap")
    print("\n| System | seeds | mean ± std over seeds | 95% CI over test items |")
    print("|---|---|---|---|")
    for a in result["arms"]:
        print(f"| {a['name']} | {a['seeds']} | {fmt(a['mean'], a['std'])} | {fmt_ci(a['ci95'])} |")
    print("\n| Step | gain | 95% CI of gain | p | verdict | AI-1 success bar |")
    print("|---|---|---|---|---|---|")
    for s in result["steps"]:
        print(f"| {s['system']} vs {s['vs']} | {s['diff']:+.3f} | {fmt_ci(s['ci95'])} | {s['p']:.4f} "
              f"| **{s['verdict']}** | {_SUCCESS_LABEL[s['ai1_success']]} |")
    print()


# --------------------------------------------------------------------------- io
def read_reference_sets(path):
    """One reference SET per source, from JSONL of {"english", "references"}.

    Section 4.4: HinGE's test split holds 468 records over 197 sources, so
    scoring per reference counts a five-reference source five times. Hypotheses
    must be aligned to the sources in this file, in its order.
    """
    sets = []
    with open(path, encoding="utf-8") as fh:
        for lineno, line in enumerate(fh, start=1):
            line = line.strip()
            if not line:
                continue
            obj = json.loads(line)
            refs = [r for r in obj.get("references", []) if str(r).strip()]
            if not refs:
                sys.exit("{}:{}: no usable references".format(path, lineno))
            sets.append(refs)
    if not sets:
        sys.exit("{}: no reference sets".format(path))
    return sets


def read_reference_sources(path):
    """The English source for each record of a --ref-jsonl file, in its order."""
    sources = []
    with open(path, encoding="utf-8") as fh:
        for lineno, line in enumerate(fh, start=1):
            line = line.strip()
            if not line:
                continue
            obj = json.loads(line)
            src = str(obj.get("english", "")).strip()
            if not src:
                sys.exit("{}:{}: no english source to anchor against".format(path, lineno))
            sources.append(src)
    return sources


def anchors(sources, sets):
    """Two reference points every results table needs, on the same metrics.

    FLOOR is the English source submitted unchanged. HinGE's references keep long
    English spans, so a system that copies its input already scores; a system
    below this line is beaten by doing nothing, and a table that does not say so
    invites the reader to rank systems by how much English they left alone.

    CEILING is reference #1 scored against the OTHER references for the same
    source -- what a human translator scores here. Scoring it against the set
    that contains it would return 100 and measure nothing. It is computed on the
    sources that have a second reference, so the floor is recomputed on that same
    subset to make the pair comparable.
    """
    out = {"floor": {"n_lines": len(sets), "metrics": score_all(sources, sets, sources=sources)}}
    multi = [i for i, s in enumerate(sets) if len(s) >= 2]
    if len(multi) >= 2:
        held = [sets[i][1:] for i in multi]
        sub = [sources[i] for i in multi]
        out["human_ceiling"] = {
            "n_lines": len(multi),
            "metrics": score_all([sets[i][0] for i in multi], held, sources=sub)}
        out["floor_on_ceiling_subset"] = {
            "n_lines": len(multi),
            "metrics": score_all(sub, held, sources=sub)}
        # SHUFFLE: reference #1 of each source against the held-out references of the
        # NEXT source in the subset -- a human translation of the wrong sentence. Each
        # side is masked against its own English. This is the validity rule the primary
        # metric was registered with: if a human translating the right sentence cannot
        # beat a human translating a different one, the metric is measuring Hindi-ness,
        # not content, and it is rejected rather than read. A rotation, not a random
        # draw, so the number reproduces without a seed.
        rot = multi[1:] + multi[:1]
        mk = markers()
        hyp_rem = [remainder(sets[i][0], sources[i], mk) for i in multi]
        ref_rem = [[remainder(r, sources[j], mk) for r in sets[j][1:]] for j in rot]
        out["shuffle"] = {
            "n_lines": len(multi),
            "metrics": {
                "chrf++": round(chrf([sets[i][0] for i in multi],
                                     [sets[j][1:] for j in rot]), 3),
                "chrf++_hi": round(score_from_stats("chrf++_hi",
                                                    _masked_chrf_stats(hyp_rem, ref_rem)), 3)}}
        ceiling = out["human_ceiling"]["metrics"]["chrf++_hi"]
        shuffle = out["shuffle"]["metrics"]["chrf++_hi"]
        out["validity"] = {"metric": PRIMARY_METRIC["metric"], "ceiling": ceiling,
                           "shuffle": shuffle, "accepted": ceiling > shuffle,
                           "rule": PRIMARY_METRIC["validity"]["accepted_if"]}
    return out


def read_lines(path):
    lines = [l.rstrip("\n") for l in Path(path).read_text(encoding="utf-8").splitlines()]
    if not lines:
        sys.exit(f"empty file: {path}")
    return lines


def check_aligned(hyps, refs, label=""):
    if len(hyps) != len(refs):
        sys.exit(f"line count mismatch {label}: {len(hyps)} hypotheses vs {len(refs)} references")


def agg(values):
    """mean +/- sample std. std is None for a single run."""
    m = statistics.mean(values)
    s = statistics.stdev(values) if len(values) > 1 else None
    return round(m, 3), (round(s, 3) if s is not None else None)


def fmt(mean, std):
    return f"{mean:.3f}" if std is None else f"{mean:.3f} ± {std:.3f}"


# ----------------------------------------------------------------------- report
def fmt_ci(ci):
    return "—" if not ci else f"[{ci[0]:.3f}, {ci[1]:.3f}]"


def print_report(path):
    rows = [json.loads(l) for l in Path(path).read_text(encoding="utf-8").splitlines() if l.strip()]
    if not rows:
        sys.exit("no results recorded yet")
    cols = ["chrf++_hi", "chrf++_hi_norm", "chrf++", "chrf++_norm", "bleu", "rouge_l", "wer", "ter"]
    head = "| System | seeds | " + " | ".join(cols) + " | primary 95% CI | CS penalty |"
    print("\n" + head)
    print("|" + "---|" * (len(cols) + 4))

    # The anchors lead the table. They are not systems and are marked as such,
    # but a system list without them is a ranking of English retention.
    anc = next((r["anchors"] for r in rows if r.get("anchors")), None)
    floor = None
    if anc:
        floor = anc["floor"]["metrics"].get("chrf++")
        for key, name in (("floor", "_English source, untouched (FLOOR)_"),
                          ("human_ceiling", "_a human translator (CEILING)_"),
                          ("shuffle", "_a human translation of the wrong sentence (SHUFFLE)_")):
            if key not in anc:
                continue
            m = anc[key]["metrics"]
            cells = [f"{m[c]:.3f}" if c in m else "—" for c in cols]
            print(f"| {name} | — | " + " | ".join(cells) + " | — | — |")

    for r in rows:
        # Results recorded before a metric was added have no entry for it. Printing
        # an em dash keeps the old rows in the table instead of crashing the report.
        cells = [fmt(r["metrics"][c]["mean"], r["metrics"][c]["std"])
                 if c in r["metrics"] else "—" for c in cols]
        primary = r["metrics"].get("chrf++_hi") or r["metrics"]["chrf++"]
        ci = fmt_ci(primary.get("ci95"))
        pen = f"{r['cs_penalty']:.3f}" if r.get("cs_penalty") is not None else "—"
        name = r["system"]
        if floor is not None and "chrf++" in r["metrics"] and r["metrics"]["chrf++"]["mean"] < floor:
            name += " ⚠ below floor"
        print(f"| {name} | {r['n_seeds']} | " + " | ".join(cells) + f" | {ci} | {pen} |")
    if anc and anc.get("validity"):
        v = anc["validity"]
        print(f"\n> {v['metric']} validity ({v['rule']}): CEILING {v['ceiling']:.2f} vs SHUFFLE "
              f"{v['shuffle']:.2f} -- **{'ACCEPTED' if v['accepted'] else 'REJECTED'}**"
              + ("" if v["accepted"] else ": the primary metric cannot tell a translation from "
                 "an unrelated Hindi sentence here. Do not rank on it."))
    if anc and "human_ceiling" in anc:
        h = anc["human_ceiling"]["metrics"]["chrf++"]
        e = anc.get("floor_on_ceiling_subset", {}).get("metrics", {}).get("chrf++")
        if e is not None and e > h:
            print(f"\n> On the {anc['human_ceiling']['n_lines']} multi-reference sources, "
                  f"untouched English scores {e:.2f} chrF++ and a human translator {h:.2f}. "
                  "On this corpus chrF++ ranks English retention, not translation quality: "
                  "read the code-mixing metrics for the ranking, and chrF++ only against "
                  "these anchors.")
    elif floor is None:
        print("\n> No anchors recorded. Score with --ref-jsonl so the do-nothing floor "
              "is computed; a table without it cannot be read as a ranking.")
    print()


def score_files(hyp_files, refs, sources=None):
    """Per-seed sentence statistics and scores for a list of hypothesis files."""
    stats, scores = [], []
    for h in hyp_files:
        hyps = read_lines(h)
        check_aligned(hyps, refs, f"({h})")
        st = sentence_stats(hyps, refs, sources)
        stats.append(st)
        scores.append(score_all(hyps, refs, st))
    return stats, scores


# ------------------------------------------------------------------------- main
def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--hyp", nargs="+", help="hypothesis file(s); one per seed")
    ap.add_argument("--ref", help="code-switched (Hinglish) reference file, one per line")
    ap.add_argument("--ref-jsonl", metavar="PATH",
                    help="multi-reference scoring: JSONL of {\"english\", \"references\"} "
                         "with one object per SOURCE, as scripts/build_sft_data.py writes to "
                         "data/sft/<corpus>/test_references.jsonl. This is the method section "
                         "4.4 committed to; --ref scores one line per reference instead, which "
                         "counts a source once per reference it happens to have")
    ap.add_argument("--mono-hyp", nargs="+", help="monolingual Hindi hypothesis file(s)")
    ap.add_argument("--mono-ref", help="monolingual Hindi reference file")
    ap.add_argument("--system", default="unnamed", help="system name for the results table")
    ap.add_argument("--vs-hyp", nargs="+", help="another system's hypothesis file(s), same refs, "
                                               "for a paired bootstrap comparison")
    ap.add_argument("--vs-system", default="other system", help="name of the --vs-hyp system")
    ap.add_argument("--compare", nargs=2, metavar=("A", "B"),
                    help="judge system A against system B under the pre-registered decision "
                         "rule; each is 'Name=glob' (one file per seed)")
    ap.add_argument("--ladder", nargs="+", metavar="SYSTEM",
                    help="judge each rung against the one below, lowest first; 'Name=glob' each")
    ap.add_argument("--bootstrap", type=int, default=1000,
                    help="bootstrap samples for confidence intervals (0 turns them off)")
    ap.add_argument("--bootstrap-seed", type=int, default=12345)
    ap.add_argument("--out", help="append the result as JSON to this file")
    ap.add_argument("--report", help="print the results table from this file and exit")
    ap.add_argument("--check-baseline", action="store_true",
                    help="compare ROUGE-L and WER against the published Gahoi et al. numbers")
    args = ap.parse_args()

    if args.report:
        print_report(args.report)
        return
    if args.ref and args.ref_jsonl:
        sys.exit("pass --ref or --ref-jsonl, not both: they define different "
                 "denominators and their scores are not comparable")

    if args.compare or args.ladder:
        # The ladder took single-reference streams only until 2026-12-01 (a merge note
        # of 11 Nov deferred reference sets so the gate's arithmetic would not change
        # invisibly). The registered primary now needs the English sources, which only
        # --ref-jsonl carries, so the ladder reads reference sets like every other
        # path: this is the visible, dated change that note asked for.
        if args.ref_jsonl:
            refs = read_reference_sets(args.ref_jsonl)
            sources = read_reference_sources(args.ref_jsonl)
        elif args.ref:
            refs, sources = read_lines(args.ref), None
        else:
            ap.error("--ref-jsonl (or --ref) is required for --compare/--ladder")
        # A, B order on the command line reads as "A against B"; the ladder runs low to high.
        specs = list(reversed(args.compare)) if args.compare else args.ladder
        result = compare_ladder([parse_system(s) for s in specs], refs,
                                args.bootstrap or 1000, args.bootstrap_seed, sources=sources)
        print_ladder(result)
        if args.out:
            Path(args.out).parent.mkdir(parents=True, exist_ok=True)
            rec = dict(result, timestamp=datetime.now(timezone.utc).isoformat(timespec="seconds"),
                       kind="comparison", ref_file=args.ref or args.ref_jsonl)
            with open(args.out, "a", encoding="utf-8") as fh:
                fh.write(json.dumps(rec) + "\n")
        return

    if not args.hyp or not (args.ref or args.ref_jsonl):
        ap.error("--hyp and one of --ref / --ref-jsonl are required")

    refs = read_reference_sets(args.ref_jsonl) if args.ref_jsonl else read_lines(args.ref)
    # The primary metric and the anchors need the English sources, which only
    # --ref-jsonl carries. With --ref the primary is absent, and the printout says so.
    sources = read_reference_sources(args.ref_jsonl) if args.ref_jsonl else None
    stats, per_seed = score_files(args.hyp, refs, sources)
    anchor_set = anchors(sources, refs) if sources is not None else None

    metrics = {}
    for k in per_seed[0]:
        mean, std = agg([s[k] for s in per_seed])
        metrics[k] = {"mean": mean, "std": std}
        if args.bootstrap:
            lo, hi = bootstrap_ci(stats, k, args.bootstrap, args.bootstrap_seed)
            metrics[k]["ci95"] = [round(lo, ROUNDING[k]), round(hi, ROUNDING[k])]

    # code-switching penalty: monolingual quality minus code-switched quality
    cs_penalty = None
    if args.mono_hyp and args.mono_ref:
        mono_refs = read_lines(args.mono_ref)
        mono = []
        for h in args.mono_hyp:
            mh = read_lines(h)
            check_aligned(mh, mono_refs, f"({h})")
            mono.append(chrf(mh, mono_refs))
        cs_penalty = round(statistics.mean(mono) - metrics["chrf++"]["mean"], 3)

    coverage = collapse_coverage()
    print(f"\nsystem : {args.system}")
    print(f"seeds  : {len(per_seed)}")
    print(f"lines  : {len(refs)}")
    print(f"lexicon: normalisation collapses {coverage['collapsed']} of {coverage['groups']} "
          f"variant groups ({DEFAULT_LEXICON.relative_to(REPO_ROOT)})")
    if args.bootstrap:
        print(f"CI     : 95%, {args.bootstrap}-sample bootstrap over test items")
    print("-" * 46)
    for k, v in metrics.items():
        ci = f"   95% CI {fmt_ci(v['ci95'])}" if "ci95" in v else ""
        print(f"  {k:<14} {fmt(v['mean'], v['std'])}{ci}")
    if cs_penalty is not None:
        print(f"  {'CS penalty':<14} {cs_penalty:.3f}   (monolingual chrF++ − code-switched chrF++)")

    gap = metrics["chrf++_norm"]["mean"] - metrics["chrf++_fold"]["mean"]
    print(f"  {'spelling gap':<14} {gap:+.3f}   (normalised minus case/punctuation-folded chrF++: "
          f"error that is spelling, not meaning)")
    if "chrf++_hi" in metrics:
        gap_hi = metrics["chrf++_hi_norm"]["mean"] - metrics["chrf++_hi"]["mean"]
        cov = hi_coverage(sources, refs)
        print(f"  {'gap (hi)':<14} {gap_hi:+.3f}   (the same gap on the produced material only)")
        print(f"  {'coverage (hi)':<14} {cov['n_scorable']} of {cov['n_sources']} sources have "
              "reference material left once retained English is masked")
    else:
        print(f"  {'no primary':<14} chrF++_hi needs the English sources: score with --ref-jsonl")

    if anchor_set:
        print("-" * 46)
        if "chrf++_hi" in metrics:
            print(f"  {'FLOOR (hi)':<14} {anchor_set['floor']['metrics']['chrf++_hi']:.3f}   "
                  "(untouched English on the primary: 0 by construction)")
            if "validity" in anchor_set:
                v = anchor_set["validity"]
                print(f"  {'CEILING (hi)':<14} {v['ceiling']:.3f}   (a human translator)")
                print(f"  {'SHUFFLE (hi)':<14} {v['shuffle']:.3f}   (a human translation of the "
                      "wrong sentence)")
                print(f"  {'validity':<14} {'ACCEPTED' if v['accepted'] else 'REJECTED'}: "
                      + ("the ceiling beats the shuffle, so the primary separates content "
                         "from Hindi-ness" if v["accepted"] else
                         "the ceiling does not beat the shuffle. The primary measures "
                         "Hindi-ness, not content, here -- do not rank on it"))
        f = anchor_set["floor"]["metrics"]["chrf++"]
        print(f"  {'FLOOR':<14} {f:.3f}   (the English source, submitted unchanged; chrF++)")
        d = metrics["chrf++"]["mean"] - f
        print(f"  {'vs floor':<14} {d:+.3f}   " +
              ("above the do-nothing baseline" if d >= 0 else
               "BELOW IT: this system loses to returning the English"))
        if "human_ceiling" in anchor_set:
            h = anchor_set["human_ceiling"]["metrics"]["chrf++"]
            e = anchor_set["floor_on_ceiling_subset"]["metrics"]["chrf++"]
            n_sub = anchor_set["human_ceiling"]["n_lines"]
            print(f"  {'CEILING':<14} {h:.3f}   (a human translator, {n_sub} multi-reference "
                  f"sources; untouched English scores {e:.3f} on the same subset)")
            if e > h:
                print(f"  {'':14} => doing nothing beats a human by {e - h:.3f} chrF++ here, so "
                      "this metric\n" + " " * 17 + "ranks English retention. Rank on the "
                      "code-mixing metrics instead.")
    elif args.ref_jsonl is None:
        print("-" * 46)
        print("  no FLOOR: --ref carries no English source. Use --ref-jsonl to anchor the score.")

    comparison = None
    if args.vs_hyp:
        vs_stats, _ = score_files(args.vs_hyp, refs, sources)
        samples = args.bootstrap or 1000
        print(f"\npaired bootstrap: {args.system} vs {args.vs_system}, {samples} samples")
        comparison = {"vs_system": args.vs_system, "vs_hyp_files": args.vs_hyp, "metrics": {}}
        for k in [m for m in per_seed[0] if m != "chrf++_fold"]:
            r = paired_bootstrap(stats, vs_stats, k, samples, args.bootstrap_seed)
            comparison["metrics"][k] = {"diff": round(r["diff"], ROUNDING[k]),
                                        "ci95": [round(x, ROUNDING[k]) for x in r["ci95"]],
                                        "p": round(r["p"], 4)}
            print(f"  {k:<14} diff {r['diff']:+.3f}   95% CI {fmt_ci(r['ci95'])}   p {r['p']:.4f}")

    if args.check_baseline:
        b = PUBLISHED_BASELINE
        print("\nbaseline reproduction check — Gahoi et al. (2022), Table 2")
        ok = True
        for k in ("rouge_l", "wer"):
            got, want = metrics[k]["mean"], b[k]
            d = abs(got - want)
            hit = d <= b["tolerance"]
            ok &= hit
            print(f"  {k:<8} got {got:.4f}  published {want:.3f}  diff {d:.4f}  "
                  f"{'PASS' if hit else 'FAIL'} (tolerance {b['tolerance']})")
        print("  => harness validated" if ok else "  => outside tolerance; do not interpret model results yet")

    if args.out:
        Path(args.out).parent.mkdir(parents=True, exist_ok=True)
        rec = {
            "timestamp": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            "system": args.system,
            "n_seeds": len(per_seed),
            "n_lines": len(refs),
            "metrics": metrics,
            "per_seed": per_seed,
            "cs_penalty": cs_penalty,
            "normalisation_coverage": coverage,
            "bootstrap": {"samples": args.bootstrap, "seed": args.bootstrap_seed},
            "comparison": comparison,
            "anchors": anchor_set,
            "hyp_files": args.hyp,
            "ref_file": args.ref or args.ref_jsonl,
        }
        with open(args.out, "a", encoding="utf-8") as fh:
            fh.write(json.dumps(rec) + "\n")
        print(f"\nappended to {args.out}")


if __name__ == "__main__":
    main()
