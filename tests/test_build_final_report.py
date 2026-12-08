"""The final-report assembler: order, sources, the --final gate, and Appendix A.  [298-89]

The report is assembled from three directories and submitted once. The properties that matter
are that nothing is silently omitted, that an unfinished section is visible with its owner on
it, and that `--final` cannot be talked into writing a draft. Each is pinned here.
"""

import tempfile
import unittest
from pathlib import Path

import pytest

docx = pytest.importorskip("docx")

from scripts.build_final_report import (APPENDIX_A_MEMBERS, SECTIONS, appendix_a_files,  # noqa: E402
                                        build, main, manifest, section_files, use_sources)

SECTION = "# {n} {t}\n\nLinear **298-00**. Written by Someone.\n\nBody with **bold** text.\n"


def text_of(path):
    document = docx.Document(path)
    parts = [p.text for p in document.paragraphs]
    for table in document.tables:
        parts += [cell.text for row in table.rows for cell in row.cells]
    return "\n".join(parts)


def headings_of(path):
    return [p.text for p in docx.Document(path).paragraphs
            if p.style.name.startswith("Heading")]


class TempTree(unittest.TestCase):
    """A complete source tree in a temporary directory, which tests then break."""

    def setUp(self):
        holder = tempfile.TemporaryDirectory()
        self.addCleanup(holder.cleanup)
        self.root = Path(holder.name)
        self.w1 = self.root / "workbook1"
        self.w2 = self.root / "workbook2"
        self.rp = self.root / "report"
        for d in (self.w1, self.w2, self.rp, self.rp / "appendix_a"):
            d.mkdir(parents=True)
        self.out = self.root / "out.docx"
        previous = use_sources(self.w1, self.w2, self.rp)
        self.addCleanup(use_sources, *previous)

    def write_complete(self):
        """Every section the template lists, plus Appendix A and B."""
        where = {"workbook1": self.w1, "workbook2": self.w2, "report": self.rp}
        for entry in SECTIONS:
            if isinstance(entry, str):
                continue
            number, title, _, _, key = entry
            name = "section_" + number.replace(".", "_") + ".md"
            (where[key] / name).write_text(SECTION.format(n=number, t=title), encoding="utf-8")
        for i, (surname, display) in enumerate(APPENDIX_A_MEMBERS, start=1):
            (self.rp / "appendix_a" / f"{i:02d}_{surname}.md").write_text(
                f"Linear **298-94**. Written by {display}.\n\nI built a thing.\n",
                encoding="utf-8")
        (self.w2 / "references.md").write_text("# References\n\nSomeone (2020). A paper.\n",
                                               encoding="utf-8")


class FinalGateTest(TempTree):

    def test_complete_sources_pass_final_and_write_the_file(self):
        self.write_complete()
        self.assertEqual(build(self.out, final=True), [])
        self.assertTrue(self.out.exists())

    def test_final_writes_nothing_when_a_section_is_missing(self):
        self.write_complete()
        (self.rp / "section_6_5.md").unlink()
        problems = build(self.out, final=True)
        self.assertTrue(any("6.5" in p for p in problems))
        self.assertFalse(self.out.exists(), "a refused --final must not leave a file behind")

    def test_a_pending_marker_in_the_markdown_blocks_final(self):
        self.write_complete()
        path = self.rp / "section_7.md"
        path.write_text(path.read_text() + "\n[PENDING: the audit re-run]\n", encoding="utf-8")
        self.assertTrue(any("PENDING" in p for p in build(self.out, final=True)))
        self.assertFalse(self.out.exists())

    def test_a_section_without_an_author_blocks_final(self):
        self.write_complete()
        (self.rp / "section_4_5.md").write_text("# 4.5 Title\n\nNo author line.\n",
                                                encoding="utf-8")
        self.assertTrue(any("does not name who wrote it" in p
                            for p in build(self.out, final=True)))

    def test_workbook1_is_exempt_from_the_author_check(self):
        # Its sections were submitted in October; see AUTHOR_LINE_REQUIRED.
        self.write_complete()
        (self.w1 / "section_1_3.md").write_text("# 1.3 Title\n\nNo author line.\n",
                                                encoding="utf-8")
        self.assertEqual(build(self.out, final=True), [])

    def test_a_citation_without_a_reference_blocks_final(self):
        self.write_complete()
        path = self.rp / "section_6_5.md"
        path.write_text(path.read_text() + "\nAs Nobody et al. (1999) showed.\n",
                        encoding="utf-8")
        self.assertTrue(any("Nobody (1999)" in p for p in build(self.out, final=True)))

    def test_main_returns_nonzero_when_final_refuses(self):
        self.write_complete()
        (self.rp / "section_8.md").unlink()
        self.assertEqual(main(["--out", str(self.out), "--final"]), 1)
        self.assertEqual(main(["--out", str(self.out)]), 0, "a draft still builds")


class DraftTest(TempTree):

    def test_a_draft_says_so_on_its_first_page_and_names_the_owner(self):
        self.write_complete()
        (self.rp / "section_5_2.md").unlink()
        problems = build(self.out, final=False)
        body = text_of(self.out)
        self.assertIn("DRAFT, NOT FOR SUBMISSION", body)
        self.assertIn(f"{len(problems)} open items", body)
        self.assertIn("Owner Waghmare, Singh, Linear 298-97", body)

    def test_a_missing_section_keeps_its_heading_so_the_order_is_visible(self):
        self.write_complete()
        (self.rp / "section_6_3.md").unlink()
        build(self.out, final=False)
        self.assertIn("6.3  Ablation Study", headings_of(self.out))


class StructureTest(TempTree):

    def test_every_template_section_appears_in_order(self):
        self.write_complete()
        build(self.out, final=True)
        headings = headings_of(self.out)
        wanted = [f"{n} {t}" for n, t, _, _, _ in
                  (e for e in SECTIONS if isinstance(e, tuple))]
        positions = [next(i for i, h in enumerate(headings) if h.startswith(w.split()[0]))
                     for w in wanted]
        self.assertEqual(positions, sorted(positions), "sections are out of template order")

    def test_the_eight_chapter_headings_are_present(self):
        self.write_complete()
        build(self.out, final=True)
        headings = headings_of(self.out)
        for chapter in (e for e in SECTIONS if isinstance(e, str)):
            self.assertIn(chapter, headings)

    def test_both_appendices_are_present(self):
        self.write_complete()
        build(self.out, final=True)
        headings = headings_of(self.out)
        self.assertIn("Appendix A  Individual Contributions", headings)
        self.assertIn("Appendix B  References", headings)

    def test_one_file_can_cover_two_sections_and_renders_once(self):
        self.write_complete()
        for n in ("6_1", "6_2"):
            (self.rp / f"section_{n}.md").unlink()
        (self.rp / "section_6_1_6_2.md").write_text(
            "# 6.1 Evaluation Harness\n\nWritten by Someone.\n\nOne body.\n\n"
            "# 6.2 Benchmark Results\n\nAnd the other.\n", encoding="utf-8")
        self.assertEqual(build(self.out, final=True), [])
        self.assertEqual(text_of(self.out).count("One body."), 1)

    def test_sections_come_from_their_own_directory_only(self):
        # 4.5 belongs to docs/report/. A file of the same name in workbook2 -- which is where
        # Workbook 2's unrelated pipeline demo lives -- must not satisfy it.
        self.write_complete()
        (self.rp / "section_4_5.md").unlink()
        (self.w2 / "section_4_5.md").write_text(SECTION.format(n="4.5", t="Wrong one"),
                                                encoding="utf-8")
        self.assertTrue(any("4.5" in p for p in build(self.out, final=True)))


class SectionFilesTest(TempTree):

    def test_every_naming_shape_on_main_resolves(self):
        (self.w1 / "1.1_background_executive_summary.md").write_text("x", encoding="utf-8")
        (self.w1 / "section_1_2.md").write_text("x", encoding="utf-8")
        (self.w1 / "section_2_3_2_4.md").write_text("x", encoding="utf-8")
        (self.rp / "section_7.md").write_text("x", encoding="utf-8")
        w1 = section_files("workbook1")
        self.assertEqual(w1["1.1"].name, "1.1_background_executive_summary.md")
        self.assertEqual(w1["1.2"].name, "section_1_2.md")
        self.assertEqual(w1["2.3"].name, "section_2_3_2_4.md")
        self.assertEqual(w1["2.4"].name, "section_2_3_2_4.md")
        self.assertEqual(section_files("report")["7"].name, "section_7.md")

    def test_appendix_files_are_not_mistaken_for_sections(self):
        (self.rp / "appendix_a.md").write_text("x", encoding="utf-8")
        self.assertEqual(section_files("report"), {})


class AppendixATest(TempTree):

    def test_a_missing_member_is_named_rather_than_omitted(self):
        self.write_complete()
        (self.rp / "appendix_a" / "03_singh.md").unlink()
        problems = build(self.out, final=False)
        self.assertTrue(any("Singh, Prakhar Kumar" in p for p in problems))
        self.assertIn("Singh, Prakhar Kumar", headings_of(self.out))

    def test_all_five_members_are_expected(self):
        self.assertEqual(len(APPENDIX_A_MEMBERS), 5)
        self.write_complete()
        self.assertTrue(all(path is not None for _, _, path in appendix_a_files()))

    def test_a_single_appendix_a_file_overrides_the_per_member_directory(self):
        self.write_complete()
        (self.rp / "appendix_a.md").write_text(
            "Written by all five.\n\nAssembled by hand.\n", encoding="utf-8")
        self.assertEqual(build(self.out, final=True), [])
        self.assertIn("Assembled by hand.", text_of(self.out))

    def test_the_readme_is_not_read_as_a_members_paragraph(self):
        self.write_complete()
        (self.rp / "appendix_a" / "README.md").write_text("How to use this.\n", encoding="utf-8")
        self.assertEqual(build(self.out, final=True), [])
        self.assertNotIn("How to use this.", text_of(self.out))


class CommittedRepositoryTest(unittest.TestCase):
    """Against the real docs/ tree, which is what will actually be submitted."""

    def test_the_committed_sources_build_as_a_draft(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "T2_Final_Report.docx"
            problems = build(out, final=False)
            self.assertTrue(out.exists())
            body = text_of(out)
            # The two sections written under 298-87 and 298-88 are on main and must be in it.
            self.assertIn("4.5 First Model Implementation", body)
            self.assertIn("6.5 Where the System Loses", body)
            # Whatever is still open must name an owner, or the draft cannot be acted on.
            for problem in problems:
                self.assertTrue("Linear" in problem or "wrote it" in problem
                                or "Appendix B" in problem, problem)

    def test_every_section_the_template_lists_has_an_owner_and_an_issue(self):
        for number, title, owner, issue, _ in manifest():
            self.assertTrue(owner, number)
            self.assertRegex(issue, r"^298-\d+$", f"{number} {title}")

    def test_no_section_number_is_claimed_twice(self):
        numbers = [e[0] for e in SECTIONS if isinstance(e, tuple)]
        self.assertEqual(len(numbers), len(set(numbers)))


if __name__ == "__main__":
    unittest.main()
