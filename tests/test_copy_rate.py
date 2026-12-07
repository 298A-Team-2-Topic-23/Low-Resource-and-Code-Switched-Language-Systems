"""The copy-rate rule §6.5.3 reports, pinned.

Section 6.5.3 says both models hand the English source back unchanged on about one sentence
in five, and that the figure is a lower bound. Both halves of that claim are properties of
the comparison rule, so the rule is pinned here: what counts as a copy, what deliberately
does not, and that the measurement stays aligned to the source line it belongs to.
"""

import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))

from copy_rate import copy_rate, measure, normalise, sources  # noqa: E402


class NormaliseTest(unittest.TestCase):

    def test_case_whitespace_and_terminal_punctuation_are_ignored(self):
        self.assertEqual(normalise("The  Cat sat ."), normalise("the cat sat"))

    def test_devanagari_danda_is_terminal_punctuation(self):
        self.assertEqual(normalise("yah sahi hai ।"), normalise("Yah sahi hai"))

    def test_interior_difference_survives(self):
        self.assertNotEqual(normalise("the cat sat"), normalise("the cat baitha"))


class CopyRateTest(unittest.TestCase):

    def test_counts_only_verbatim_hand_backs(self):
        src = ["Please submit the form.", "The meeting is on Friday.", "He went home."]
        hyp = ["please submit the form",          # a copy
               "Meeting Friday tak hai.",         # translated
               "He went home ."]                 # a copy
        copies, compared, indices = copy_rate(hyp, src)
        self.assertEqual((copies, compared, indices), (2, 3, [0, 2]))

    def test_decorated_copy_is_not_counted_so_the_figure_is_a_lower_bound(self):
        # The registration records M2 run A decorating copied English with Hindi function
        # words. That is still copying, and this rule does not count it -- which is why
        # §6.5.3 reports a lower bound rather than a failure count.
        src = ["The meeting is on Friday."]
        copies, _, _ = copy_rate(["The meeting is on Friday hai."], src)
        self.assertEqual(copies, 0)

    def test_alignment_is_positional_not_set_membership(self):
        # Two sources, two hypotheses, each equal to the OTHER source. Nothing was translated,
        # but nothing is a copy of its own source either, and a set-based rule would say 2.
        src = ["Alpha one.", "Beta two."]
        copies, compared, _ = copy_rate(["Beta two.", "Alpha one."], src)
        self.assertEqual((copies, compared), (0, 2))

    def test_compares_only_the_overlap_when_a_file_is_short(self):
        src = ["a", "b", "c"]
        copies, compared, _ = copy_rate(["a", "b"], src)
        self.assertEqual((copies, compared), (2, 2))

    def test_empty_hypothesis_file_is_not_a_copy_of_anything(self):
        copies, compared, _ = copy_rate([], ["a", "b"])
        self.assertEqual((copies, compared), (0, 0))


class EndToEndTest(unittest.TestCase):

    def test_sources_and_measure_round_trip(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            refs = tmp / "test_references.jsonl"
            refs.write_text("".join(
                json.dumps({"english": e, "references": ["x"]}) + "\n"
                for e in ["One two.", "Three four."]), encoding="utf-8")
            hyp = tmp / "hyp.txt"
            hyp.write_text("one two\nteen chaar hai.\n", encoding="utf-8")

            self.assertEqual(sources(refs), ["One two.", "Three four."])
            row = measure(hyp, sources(refs))
            self.assertEqual(row["copies"], 1)
            self.assertEqual(row["compared"], 2)
            self.assertEqual(row["rate"], 0.5)
            self.assertEqual(row["example_lines"], [1])


class ReportedFiguresTest(unittest.TestCase):
    """The two figures §6.5.3 prints, if the artifacts are in the clone."""

    def test_committed_hypotheses_match_the_section(self):
        root = Path(__file__).resolve().parent.parent
        refs = root / "data" / "sft" / "hinge" / "test_references.jsonl"
        expected = {"results/m1.test.txt": 38, "results/m2.s42.test.txt": 45}
        if not refs.exists():
            self.skipTest("test_references.jsonl not in this clone; run the pipeline")
        source_lines = sources(refs)
        self.assertEqual(len(source_lines), 197)
        for name, copies in expected.items():
            path = root / name
            if not path.exists():
                self.skipTest(f"{name} not in this clone")
            row = measure(path, source_lines)
            self.assertEqual(row["compared"], 197, name)
            self.assertEqual(row["copies"], copies, name)


if __name__ == "__main__":
    unittest.main()
