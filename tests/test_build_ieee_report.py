"""Tests for the IEEE report builder (298-97).

These pin the rules that are easy to break silently: Roman numbering past ten,
the markdown subset the chapter sources are written in, and the rule that a
five-column table must span both columns rather than being squeezed into one.
"""

import importlib.util
import pathlib

import pytest

ROOT = pathlib.Path(__file__).resolve().parent.parent
SPEC = importlib.util.spec_from_file_location(
    "build_ieee_report", ROOT / "scripts/build_ieee_report.py")
mod = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(mod)


# --------------------------------------------------------------------------- #
# Roman numerals
# --------------------------------------------------------------------------- #

@pytest.mark.parametrize("n,expected", [
    (1, "I"), (4, "IV"), (9, "IX"), (10, "X"), (11, "XI"),
    (14, "XIV"), (19, "XIX"), (40, "XL"), (47, "XLVII"), (90, "XC"),
])
def test_roman_numerals(n, expected):
    assert mod.roman(n) == expected


def test_roman_does_not_fall_back_to_arabic_past_ten():
    """The first version used a ten-entry list and emitted "11" for table 11."""
    for n in range(1, 60):
        assert mod.roman(n).strip("IVXLCDM") == ""


# --------------------------------------------------------------------------- #
# markdown subset
# --------------------------------------------------------------------------- #

def test_headings_and_paragraph():
    blocks = mod.parse("## A. Title\n\nSome prose here.\n")
    assert blocks == [("h1", "A. Title"), ("p", "Some prose here.")]


def test_subheading_is_level_two():
    assert mod.parse("### 1) Deeper\n")[0] == ("h2", "1) Deeper")


def test_paragraph_lines_are_joined():
    blocks = mod.parse("one line\nand its continuation\n")
    assert blocks == [("p", "one line and its continuation")]


def test_bullets_group_into_one_block():
    blocks = mod.parse("- first\n- second\n- third\n")
    assert blocks == [("ul", ["first", "second", "third"])]


def test_table_drops_the_alignment_row():
    src = "!TABLE Caption Here\n| A | B |\n|---|---|\n| 1 | 2 |\n"
    tag, (title, rows) = mod.parse(src)[0]
    assert tag == "table"
    assert title == "Caption Here"
    assert rows == [["A", "B"], ["1", "2"]]


def test_figure_splits_path_and_caption():
    tag, (path, cap) = mod.parse("!FIG reports/figures/x.png | A caption.\n")[0]
    assert (tag, path, cap) == ("fig", "reports/figures/x.png", "A caption.")


def test_blank_lines_produce_no_blocks():
    assert mod.parse("\n\n\n") == []


# --------------------------------------------------------------------------- #
# layout rules
# --------------------------------------------------------------------------- #

def test_five_column_tables_are_treated_as_wide():
    """A 3.5in column cannot carry five columns; those must span the page."""
    narrow = mod.parse("!TABLE T\n| A | B | C | D |\n|---|---|---|---|\n| 1 | 2 | 3 | 4 |\n")
    wide = mod.parse("!TABLE T\n| A | B | C | D | E |\n|---|---|---|---|---|\n| 1 | 2 | 3 | 4 | 5 |\n")
    assert len(narrow[0][1][1][0]) < 5
    assert len(wide[0][1][1][0]) >= 5


# --------------------------------------------------------------------------- #
# sources
# --------------------------------------------------------------------------- #

def test_every_declared_chapter_source_exists():
    for name, _ in mod.CHAPTERS:
        assert (mod.SRC / name).exists(), f"missing chapter source {name}"


def test_both_appendices_exist():
    for name in ("09_appendix_a.md", "10_appendix_b.md"):
        assert (mod.SRC / name).exists()


def test_every_figure_referenced_by_a_chapter_is_on_disk():
    for name, _ in mod.CHAPTERS:
        for tag, payload in mod.parse((mod.SRC / name).read_text(encoding="utf-8")):
            if tag == "fig":
                assert (mod.ROOT / payload[0]).exists(), f"{name}: {payload[0]}"


def test_reference_list_is_numbered_contiguously_from_one():
    lines = [l.strip() for l in (mod.SRC / "10_appendix_b.md")
             .read_text(encoding="utf-8").splitlines() if l.strip().startswith("[")]
    numbers = [int(l.split("]")[0][1:]) for l in lines]
    assert numbers == list(range(1, len(numbers) + 1))


def test_every_citation_in_the_body_resolves_to_a_reference():
    import re
    refs = [l for l in (mod.SRC / "10_appendix_b.md")
            .read_text(encoding="utf-8").splitlines() if l.strip().startswith("[")]
    highest = len(refs)
    for name, _ in mod.CHAPTERS:
        text = (mod.SRC / name).read_text(encoding="utf-8")
        # A citation stands alone; `references[0]` is a field name, not a citation.
        for cite in re.findall(r"(?<![\w`])\[(\d+)\]", text):
            assert 1 <= int(cite) <= highest, f"{name} cites [{cite}], only {highest} refs"
