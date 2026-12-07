#!/usr/bin/env python3
"""Render the final report as an IEEE-format .docx (T2.A7.docx).

Linear 298-89. The companion to build_final_report.py: that script assembles the
full working record from docs/workbook1, docs/workbook2 and docs/report. This one
renders the condensed, submission-formatted report from docs/report/ieee/ in IEEE
two-column style.

Two builders rather than one because they answer different questions. The working
record is complete and long; the submission is IEEE-formatted and has to fit a
sensible page count. Keeping them apart means condensing for the submission never
deletes evidence from the record.

Usage
-----
  python3 scripts/build_ieee_report.py            # -> reports/final/T2.A7.docx
  python3 scripts/build_ieee_report.py --check    # parse only, report word counts
"""

import argparse
import pathlib
import re
import sys

from docx import Document
from docx.enum.section import WD_SECTION
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Inches, Pt

ROOT = pathlib.Path(__file__).resolve().parent.parent
SRC = ROOT / "docs/report/ieee"
OUT = ROOT / "reports/final/T2.A7.docx"

BODY_PT = 9.5          # IEEE body is 10pt; 9.5 keeps a 45k-word project report sane
SMALL_PT = 8.0
FONT = "Times New Roman"

# Chapter files in order. The number is the chapter heading's Roman numeral.
CHAPTERS = [
    ("01_introduction.md", "INTRODUCTION"),
    ("02_management.md", "DATA AND PROJECT MANAGEMENT PLAN"),
    ("03_data.md", "DATA ENGINEERING"),
    ("04_models.md", "MODEL DEVELOPMENT"),
    ("05_prototype.md", "PROTOTYPE AND SYSTEM IMPLEMENTATION"),
    ("06_evaluation.md", "BENCHMARKING, EVALUATION AND FAILURE STUDY"),
    ("07_reproducibility.md", "REPRODUCIBILITY"),
    ("08_298b.md", "CONCLUSIONS AND THE 298B PLAN"),
]
ROMAN = ["I", "II", "III", "IV", "V", "VI", "VII", "VIII", "IX", "X"]

_NUMERALS = [(1000, "M"), (900, "CM"), (500, "D"), (400, "CD"), (100, "C"), (90, "XC"),
             (50, "L"), (40, "XL"), (10, "X"), (9, "IX"), (5, "V"), (4, "IV"), (1, "I")]


def roman(n):
    """IEEE numbers tables in Roman numerals, and there are more than ten of them."""
    out = []
    for value, sym in _NUMERALS:
        while n >= value:
            out.append(sym)
            n -= value
    return "".join(out)


# --------------------------------------------------------------------------- #
# low-level docx helpers
# --------------------------------------------------------------------------- #

def set_columns(section, count, space_twips=360):
    """IEEE is two-column. python-docx has no API for it, so set w:cols directly."""
    cols = section._sectPr.xpath("./w:cols")[0]
    cols.set(qn("w:num"), str(count))
    cols.set(qn("w:space"), str(space_twips))
    cols.set(qn("w:equalWidth"), "1")


def style_run(run, size=BODY_PT, bold=False, italic=False, mono=False):
    run.font.name = "Consolas" if mono else FONT
    run.font.size = Pt(size - 0.5 if mono else size)
    run.bold = bold
    run.italic = italic
    # east-asian font must be set too or Word substitutes
    rpr = run._element.get_or_add_rPr()
    rfonts = rpr.find(qn("w:rFonts"))
    if rfonts is None:
        rfonts = OxmlElement("w:rFonts"); rpr.append(rfonts)
    rfonts.set(qn("w:ascii"), run.font.name)
    rfonts.set(qn("w:hAnsi"), run.font.name)


INLINE = re.compile(r"(\*\*.+?\*\*|\*[^*]+?\*|`[^`]+?`)")


def add_rich(par, text, size=BODY_PT):
    """Render **bold**, *italic* and `code` inside one paragraph."""
    for piece in INLINE.split(text):
        if not piece:
            continue
        if piece.startswith("**") and piece.endswith("**"):
            style_run(par.add_run(piece[2:-2]), size, bold=True)
        elif piece.startswith("`") and piece.endswith("`"):
            style_run(par.add_run(piece[1:-1]), size, mono=True)
        elif piece.startswith("*") and piece.endswith("*") and len(piece) > 2:
            style_run(par.add_run(piece[1:-1]), size, italic=True)
        else:
            style_run(par.add_run(piece), size)


def body_par(doc, text, size=BODY_PT, first_indent=0.2, space_after=0):
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    pf = p.paragraph_format
    pf.first_line_indent = Inches(first_indent)
    pf.space_after = Pt(space_after)
    pf.space_before = Pt(0)
    pf.line_spacing = 1.0
    add_rich(p, text, size)
    return p


def bullet(doc, text, size=BODY_PT):
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    pf = p.paragraph_format
    pf.left_indent = Inches(0.18)
    pf.first_line_indent = Inches(-0.10)
    pf.space_after = Pt(1)
    pf.line_spacing = 1.0
    add_rich(p, "•  " + text, size)
    return p


def chapter_heading(doc, roman, title):
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    pf = p.paragraph_format
    pf.space_before = Pt(10)
    pf.space_after = Pt(4)
    style_run(p.add_run(f"{roman}.  {title}"), BODY_PT + 0.5)
    return p


def sub_heading(doc, text, level=1):
    p = doc.add_paragraph()
    pf = p.paragraph_format
    pf.space_before = Pt(7)
    pf.space_after = Pt(2)
    if level == 1:
        style_run(p.add_run(text), BODY_PT, italic=True, bold=True)
    else:
        pf.left_indent = Inches(0.12)
        style_run(p.add_run(text), BODY_PT, italic=True)
    return p


def caption(doc, text, above):
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    pf = p.paragraph_format
    pf.space_before = Pt(4 if above else 2)
    pf.space_after = Pt(2 if above else 6)
    add_rich(p, text, SMALL_PT)
    return p


def _section_break(doc, ncols):
    """End the current section here, with ncols columns, continuously.

    A section's own w:sectPr lives in the LAST paragraph of that section, so
    emitting one closes the region above it. Wrapping a table between a 2-column
    break and a 1-column break is how IEEE's full-width table* is expressed in
    Word: the table lands in a one-column section and the body resumes in two.
    """
    p = doc.add_paragraph()
    p.paragraph_format.space_after = Pt(0)
    p.paragraph_format.space_before = Pt(0)
    pPr = p._p.get_or_add_pPr()
    sectPr = OxmlElement("w:sectPr")
    typ = OxmlElement("w:type"); typ.set(qn("w:val"), "continuous"); sectPr.append(typ)
    size = OxmlElement("w:pgSz")
    size.set(qn("w:w"), "12240"); size.set(qn("w:h"), "15840"); sectPr.append(size)
    mar = OxmlElement("w:pgMar")
    for k, v in (("top", "1080"), ("bottom", "1440"), ("left", "900"),
                 ("right", "900"), ("header", "720"), ("footer", "720"), ("gutter", "0")):
        mar.set(qn(f"w:{k}"), v)
    sectPr.append(mar)
    cols = OxmlElement("w:cols")
    cols.set(qn("w:num"), str(ncols)); cols.set(qn("w:space"), "360")
    cols.set(qn("w:equalWidth"), "1")
    sectPr.append(cols)
    pPr.append(sectPr)


def add_table(doc, rows, number, title):
    caption(doc, f"TABLE {number}. {title}", above=True)
    t = doc.add_table(rows=len(rows), cols=len(rows[0]))
    t.style = "Table Grid"
    t.autofit = True
    for i, row in enumerate(rows):
        for j, cell in enumerate(row):
            c = t.cell(i, j)
            c.text = ""
            p = c.paragraphs[0]
            p.paragraph_format.space_after = Pt(0)
            p.paragraph_format.space_before = Pt(0)
            p.paragraph_format.line_spacing = 1.0
            add_rich(p, cell, SMALL_PT - 0.5)
            if i == 0:
                for r in p.runs:
                    r.bold = True
    doc.add_paragraph().paragraph_format.space_after = Pt(3)
    return t


# --------------------------------------------------------------------------- #
# markdown subset parser
# --------------------------------------------------------------------------- #

def parse(text):
    """Yield ('h1'|'h2'|'p'|'ul'|'table'|'fig', payload)."""
    blocks = []
    lines = text.splitlines()
    i = 0
    while i < len(lines):
        line = lines[i]
        s = line.strip()
        if not s:
            i += 1
            continue
        if s.startswith("### "):
            blocks.append(("h2", s[4:].strip())); i += 1
        elif s.startswith("## "):
            blocks.append(("h1", s[3:].strip())); i += 1
        elif s.startswith("!FIG"):
            _, _, rest = s.partition(" ")
            path, _, cap = rest.partition("|")
            blocks.append(("fig", (path.strip(), cap.strip()))); i += 1
        elif s.startswith("!TABLE"):
            _, _, title = s.partition(" ")
            rows = []
            i += 1
            while i < len(lines) and lines[i].strip().startswith("|"):
                cells = [c.strip() for c in lines[i].strip().strip("|").split("|")]
                if not all(set(c) <= set("-: ") for c in cells):
                    rows.append(cells)
                i += 1
            blocks.append(("table", (title.strip(), rows)))
        elif s.startswith("- "):
            items = []
            while i < len(lines) and lines[i].strip().startswith("- "):
                items.append(lines[i].strip()[2:].strip()); i += 1
            blocks.append(("ul", items))
        else:
            buf = []
            while i < len(lines) and lines[i].strip() and not re.match(
                    r"^\s*(#{2,3} |- |!FIG|!TABLE|\|)", lines[i]):
                buf.append(lines[i].strip()); i += 1
            blocks.append(("p", " ".join(buf)))
    return blocks


# --------------------------------------------------------------------------- #
# document
# --------------------------------------------------------------------------- #

TITLE = ("Low-Resource and Code-Switched Language Systems: An Adaptation and "
         "Evaluation Framework for Hindi–English (Hinglish) Generation")
AUTHORS = ("Savalia, Jenil Sanjaybhai · Shevkar, Yash · Singh, Prakhar Kumar · "
           "Thomas Lnu, Shibin Biji · Waghmare, Sarvesh")
AFFIL = ("Department of Applied Data Science, San José State University — "
         "DATA 298A, Section 11, Topic 23, Team 2")


def front_matter(doc):
    sec = doc.sections[0]
    sec.top_margin = Inches(0.75)
    sec.bottom_margin = Inches(1.0)
    sec.left_margin = Inches(0.625)
    sec.right_margin = Inches(0.625)
    set_columns(sec, 1)

    p = doc.add_paragraph(); p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_after = Pt(6)
    style_run(p.add_run(TITLE), 19)

    for text, size, italic in ((AUTHORS, 10.5, False), (AFFIL, 9.5, True)):
        p = doc.add_paragraph(); p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p.paragraph_format.space_after = Pt(3)
        style_run(p.add_run(text), size, italic=italic)

    meta = SRC / "00_front.md"
    links = [l.strip() for l in meta.read_text(encoding="utf-8").splitlines()
             if l.startswith("@")]
    for l in links:
        p = doc.add_paragraph(); p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p.paragraph_format.space_after = Pt(2)
        add_rich(p, l[1:].strip(), 9.0)

    doc.add_paragraph().paragraph_format.space_after = Pt(2)

    # two columns from here on
    new = doc.add_section(WD_SECTION.CONTINUOUS)
    new.top_margin = Inches(0.75); new.bottom_margin = Inches(1.0)
    new.left_margin = Inches(0.625); new.right_margin = Inches(0.625)
    set_columns(new, 2)

    body = meta.read_text(encoding="utf-8")
    for tag, label in (("ABSTRACT", "Abstract—"), ("INDEX", "Index Terms—")):
        m = re.search(rf"^!{tag}\s*\n(.+?)(?=\n!|\Z)", body, re.S | re.M)
        if not m:
            continue
        p = doc.add_paragraph(); p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
        p.paragraph_format.space_after = Pt(5)
        p.paragraph_format.line_spacing = 1.0
        style_run(p.add_run(label), BODY_PT, bold=True, italic=True)
        add_rich(p, " ".join(m.group(1).split()), BODY_PT)


def render(doc, blocks, counters):
    for tag, payload in blocks:
        if tag == "h1":
            sub_heading(doc, payload, 1)
        elif tag == "h2":
            sub_heading(doc, payload, 2)
        elif tag == "p":
            body_par(doc, payload, space_after=3)
        elif tag == "ul":
            for item in payload:
                bullet(doc, item)
            doc.paragraphs[-1].paragraph_format.space_after = Pt(4)
        elif tag == "table":
            title, rows = payload
            if rows:
                counters["table"] += 1
                # Five or more columns will not read in a 3.5" column, so span both.
                wide = len(rows[0]) >= 5
                if wide:
                    _section_break(doc, 2)
                add_table(doc, rows, roman(counters["table"]), title)
                if wide:
                    _section_break(doc, 1)
        elif tag == "fig":
            path, cap = payload
            f = ROOT / path
            if not f.exists():
                print(f"  missing figure: {path}", file=sys.stderr)
                continue
            counters["fig"] += 1
            p = doc.add_paragraph(); p.alignment = WD_ALIGN_PARAGRAPH.CENTER
            p.paragraph_format.space_before = Pt(4)
            p.paragraph_format.space_after = Pt(1)
            p.add_run().add_picture(str(f), width=Inches(3.3))
            caption(doc, f"Fig. {counters['fig']}.  {cap}", above=False)


def appendices(doc, counters):
    for name, title in (("09_appendix_a.md", "APPENDIX A — INDIVIDUAL CONTRIBUTIONS"),
                        ("10_appendix_b.md", "APPENDIX B — REFERENCES")):
        f = SRC / name
        if not f.exists():
            continue
        chapter_heading(doc, "", title)
        if name.startswith("10"):
            for line in f.read_text(encoding="utf-8").splitlines():
                s = line.strip()
                if not s or s.startswith("#"):
                    continue
                p = doc.add_paragraph()
                p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
                pf = p.paragraph_format
                pf.left_indent = Inches(0.22); pf.first_line_indent = Inches(-0.22)
                pf.space_after = Pt(1); pf.line_spacing = 1.0
                add_rich(p, s, SMALL_PT + 0.5)
        else:
            render(doc, parse(f.read_text(encoding="utf-8")), counters)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--check", action="store_true", help="parse only; print word counts")
    args = ap.parse_args(argv)

    missing = [n for n, _ in CHAPTERS if not (SRC / n).exists()]
    if missing:
        raise SystemExit("missing source files: " + ", ".join(missing))

    if args.check:
        total = 0
        for name, _ in CHAPTERS + [("09_appendix_a.md", ""), ("10_appendix_b.md", "")]:
            f = SRC / name
            if not f.exists():
                continue
            w = len(f.read_text(encoding="utf-8").split())
            total += w
            print("%-28s %6d words" % (name, w))
        print("%-28s %6d words  (~%.1f two-column pages)" % ("TOTAL", total, total / 1050))
        return 0

    doc = Document()
    normal = doc.styles["Normal"]
    normal.font.name = FONT
    normal.font.size = Pt(BODY_PT)
    front_matter(doc)

    counters = {"table": 0, "fig": 0}
    for idx, (name, title) in enumerate(CHAPTERS):
        chapter_heading(doc, ROMAN[idx], title)
        render(doc, parse((SRC / name).read_text(encoding="utf-8")), counters)
    appendices(doc, counters)

    OUT.parent.mkdir(parents=True, exist_ok=True)
    doc.save(OUT)
    print(f"wrote {OUT}  ({counters['table']} tables, {counters['fig']} figures)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
