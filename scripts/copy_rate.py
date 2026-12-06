#!/usr/bin/env python3
"""How often a system hands the English source back unchanged.  [Linear 298-88, §6.5.3]

Section 6.5.3 reports that both models return the source untranslated on about one sentence
in five. That number has to be regenerable from a clean clone rather than typed in, so it
lives here and `tests/test_copy_rate.py` pins the comparison rule.

A hypothesis counts as a copy when it equals its English source after case-folding,
whitespace collapsing and stripping terminal punctuation. That is deliberately strict: it
counts verbatim hand-backs only, not near-copies with a Hindi word appended, so the figure is
a LOWER BOUND on copying. Reporting it as a lower bound is the point -- a looser rule would
need a judgement call about how much decoration stops something being a copy, and §6.4's
coded failure study is where that judgement belongs.

Usage
-----
  python scripts/copy_rate.py                       # every file §6.5.3 cites
  python scripts/copy_rate.py --hyp results/m1.test.txt
  python scripts/copy_rate.py --json               # machine-readable
"""
import argparse
import json
import sys
import unicodedata
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
REFERENCES = ROOT / "data" / "sft" / "hinge" / "test_references.jsonl"
# The two hypothesis files in the repository. The reported three-epoch M2's generations were
# not retained (reports/m1_m2_comparison.md §6), so it cannot be measured here at all.
DEFAULT_HYPS = (
    ROOT / "results" / "m1.test.txt",
    ROOT / "results" / "m2.s42.test.txt",
)
# Devanagari danda and double danda, which a Romanisation step can leave behind.
TERMINAL = " \t.!?,;:।॥"


def normalise(text):
    """Case-folded, whitespace-collapsed, terminal punctuation stripped, NFC."""
    text = unicodedata.normalize("NFC", text)
    return " ".join(text.split()).casefold().strip(TERMINAL)


def sources(path=REFERENCES):
    with Path(path).open(encoding="utf-8") as handle:
        return [json.loads(line)["english"] for line in handle if line.strip()]


def copy_rate(hyp_lines, source_lines):
    """(copies, compared, indices) over the lines the two have in common."""
    n = min(len(hyp_lines), len(source_lines))
    indices = [i for i in range(n) if normalise(hyp_lines[i]) == normalise(source_lines[i])]
    return len(indices), n, indices


def relative(path):
    """Repo-relative where possible, so output is the same from any working directory."""
    try:
        return str(Path(path).resolve().relative_to(ROOT))
    except ValueError:
        return str(path)


def measure(hyp_path, source_lines):
    lines = Path(hyp_path).read_text(encoding="utf-8").splitlines()
    copies, compared, indices = copy_rate(lines, source_lines)
    return {
        "hypothesis": relative(hyp_path),
        "lines": len(lines),
        "compared": compared,
        "copies": copies,
        "rate": round(copies / compared, 4) if compared else None,
        "example_lines": [i + 1 for i in indices[:5]],
    }


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--hyp", type=Path, action="append",
                    help="hypothesis file, one line per source; repeatable")
    ap.add_argument("--references", type=Path, default=REFERENCES,
                    help="test_references.jsonl, for the `english` field")
    ap.add_argument("--json", action="store_true", help="emit JSON instead of a table")
    args = ap.parse_args(argv)

    if not args.references.exists():
        print(f"no references at {args.references}; run the pipeline first", file=sys.stderr)
        return 2
    source_lines = sources(args.references)
    hyps = args.hyp or [p for p in DEFAULT_HYPS if p.exists()]
    if not hyps:
        print("no hypothesis files found", file=sys.stderr)
        return 2

    rows = [measure(p, source_lines) for p in hyps]
    if args.json:
        print(json.dumps({"n_sources": len(source_lines), "systems": rows}, indent=2))
        return 0

    print(f"{len(source_lines)} sources from {relative(args.references)}")
    print(f"{'hypothesis':40s} {'copies':>12s} {'rate':>8s}")
    print("-" * 62)
    for row in rows:
        print(f"{row['hypothesis']:40s} {row['copies']:>5d} / {row['compared']:<4d} "
              f"{row['rate']:>7.1%}")
    print("\nA copy is a verbatim hand-back after case, whitespace and terminal punctuation\n"
          "are normalised, so these are lower bounds on copying. See docs/report/section_6_5.md.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
