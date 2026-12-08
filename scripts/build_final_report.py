"""Build the DATA 298A final report from the Markdown already in the repository.

Usage:  python scripts/build_final_report.py [--out reports/final/T2_Final_Report.docx] [--final]
        python scripts/build_final_report.py --manifest     # what is on main, what is missing

Three source directories, because the report is cumulative and nothing is retyped:

    sections 1-2        docs/workbook1/     submitted 7 October, unchanged
    sections 3-4.4      docs/workbook2/     submitted 11 November, unchanged
    sections 4.5-8, A   docs/report/        written for this report
    Appendix B          docs/workbook2/references.md

Prose stays where its author committed it; this script only assembles, exactly as
scripts/build_workbook2.py does for Workbook 2, and it shares that script's Markdown renderer
so the two documents cannot drift apart in formatting.

A section that is not on main yet is not an error while drafting: it renders as a highlighted
[PENDING: ...] line naming its owner and Linear issue, and the cover page says the file is a
draft with a count of open items. `--final` writes nothing and exits 1 while any of that
remains, or while a section does not name who wrote it, or while an in-text citation has no
entry in Appendix B. So a draft cannot be submitted by accident, and an owner can see where
their section goes before they have written it.

Appendix A is assembled from one file per member under docs/report/appendix_a/, so five people
can commit their own paragraph without touching each other's work. A missing member is listed
by name as an open item rather than silently omitted.

It needs no .docx template, so it runs from a clean clone.
"""
import argparse
import re
import sys
from pathlib import Path

from docx.enum.text import WD_ALIGN_PARAGRAPH

sys.path.insert(0, str(Path(__file__).resolve().parent))
from build_report import (LINEAR, MEMBERS, REPO, ROOT, TITLE, new_document)  # noqa: E402
from build_workbook2 import Renderer, missing_references  # noqa: E402

WORKBOOK1 = ROOT / "docs" / "workbook1"
WORKBOOK2 = ROOT / "docs" / "workbook2"
REPORT = ROOT / "docs" / "report"
DEFAULT_OUT = ROOT / "reports" / "final" / "T2_Final_Report.docx"
REPORT_DATE = "December 7, 2026"

W1, W2, RP = "workbook1", "workbook2", "report"
DIRS = {W1: WORKBOOK1, W2: WORKBOOK2, RP: REPORT}

# The final report's own order. A string is a chapter heading; a tuple is
# (number, title, owner, Linear issue, which source directory).
SECTIONS = [
    "1  Introduction",
    ("1.1", "Project Background and Executive Summary", "Savalia", "298-32", W1),
    ("1.2", "Project Requirements", "Waghmare", "298-33", W1),
    ("1.3", "Project Deliverables", "Singh", "298-34", W1),
    ("1.4", "Technology and Solution Survey", "Thomas Lnu", "298-35", W1),
    ("1.5", "Literature Survey of Existing Research", "Shevkar", "298-36", W1),
    "2  Data and Project Management Plan",
    ("2.1", "Data Management Plan", "Shevkar", "298-37", W1),
    ("2.2", "Project Management Plan", "Savalia", "298-37", W1),
    ("2.3", "Project Resource Requirements and Plan", "Singh", "298-37", W1),
    ("2.4", "Project Schedule", "Singh", "298-37", W1),
    "3  Data Engineering",
    ("3.1", "Data Process", "Shevkar", "298-57", W2),
    ("3.2", "Data Collection", "Shevkar", "298-57", W2),
    ("3.3", "Data Pre-processing", "Thomas Lnu", "298-63", W2),
    ("3.4", "Data Transformation", "Thomas Lnu", "298-63", W2),
    ("3.5", "Data Preparation", "Shevkar", "298-64", W2),
    ("3.6", "Data Statistics", "Waghmare", "298-65", W2),
    "4  Model Development",
    ("4.1", "Model Proposals", "Savalia", "298-66", W2),
    ("4.2", "Model Supports", "Singh", "298-67", W2),
    ("4.3", "Model Comparison and Justification", "Shevkar", "298-69", W2),
    ("4.4", "Model Evaluation Methods", "Thomas Lnu", "298-68", W2),
    ("4.5", "First Model Implementation", "Waghmare", "298-87", RP),
    ("4.6", "Baseline Reproduction", "Thomas Lnu", "298-91", RP),
    "5  Prototype and System Implementation",
    ("5.1", "System Architecture", "Waghmare, Singh", "298-97", RP),
    ("5.2", "Deployment", "Waghmare, Singh", "298-97", RP),
    ("5.3", "Demonstration Evidence", "Waghmare, Singh", "298-97", RP),
    "6  Evaluation and Results",
    ("6.1", "Evaluation Harness", "Thomas Lnu", "298-92", RP),
    ("6.2", "Benchmark Results", "Thomas Lnu", "298-92", RP),
    ("6.3", "Ablation Study", "Thomas Lnu", "298-83", RP),
    ("6.4", "Failure Study", "Savalia", "298-93", RP),
    ("6.5", "Where the System Loses", "Waghmare", "298-88", RP),
    "7  Reproducibility",
    ("7", "Reproducibility", "Shevkar", "298-95", RP),
    "8  Plan for 298B",
    ("8", "Plan for 298B", "Shevkar", "298-96", RP),
]

# Appendix A: one file per member, so five people never edit the same file. Surname first,
# because that is how MEMBERS and the cover page order them.
APPENDIX_A_DIR = REPORT / "appendix_a"
APPENDIX_A_MEMBERS = [
    ("savalia", "Savalia, Jenil Sanjaybhai"),
    ("shevkar", "Shevkar, Yash"),
    ("singh", "Singh, Prakhar Kumar"),
    ("thomas", "Thomas Lnu, Shibin Biji"),
    ("waghmare", "Waghmare, Sarvesh"),
]
APPENDIX_B = WORKBOOK2 / "references.md"


def use_sources(workbook1=WORKBOOK1, workbook2=WORKBOOK2, report=REPORT):
    """Point the builder at a different source tree, and return the previous one.

    The three directories are module state because every function below needs them and
    threading them through would add an argument to six signatures for one caller. This is
    that caller: tests build a complete report from a temporary tree, so they must be able to
    say where it is, and they restore what they found.
    """
    global APPENDIX_A_DIR, APPENDIX_B
    previous = (DIRS[W1], DIRS[W2], DIRS[RP])
    DIRS[W1], DIRS[W2], DIRS[RP] = Path(workbook1), Path(workbook2), Path(report)
    APPENDIX_A_DIR = DIRS[RP] / "appendix_a"
    APPENDIX_B = DIRS[W2] / "references.md"
    return previous

# On disk in a source directory but deliberately not part of this document.
NOT_ASSEMBLED = {
    W1: {"references_and_checklist.md"},          # superseded by Appendix B
    W2: {"ASSEMBLY.md", "references.md", "carry_forward.md", "submission_checklist.md",
         "self_assessment.md",
         # rubric line 4.5 of Workbook 2 -- the live pipeline demo, not Template 4.5
         "section_4_5_pipeline_demo.md"},
    # ASSEMBLY.md is the working note on how to run this script; the Template 9 deck
    # (298-98) is a presentation source, not a report section.
    RP: {"ASSEMBLY.md", "presentation_template9.md"},
}

AUTHOR_LINE = re.compile(r"(Written by|Author:|Authors:)")
# Which source directories must name their author inside the file. Workbook 1's sections were
# submitted on 7 October and graded then; three of its files carry no author line, their
# authorship is asserted in the cover table and in Appendix A, and editing submitted work to
# satisfy a check added in December would be the wrong fix. Workbook 2's nine sections all
# carry one already, and every section written for this report must.
AUTHOR_LINE_REQUIRED = {W2, RP}
# 1.1 or 1_1 after an optional "section_" prefix; "7" alone is a whole chapter.
PAIR = re.compile(r"(\d)[._](\d)")
CHAPTER = re.compile(r"^(\d)$")


def section_files(key):
    """Map each section number in one source directory to the file that holds it.

    Handles every naming shape already on main: section_1_2.md, section_2_3_2_4.md,
    section_3_1_3_2.md, 1.1_background_executive_summary.md, and section_7.md.
    """
    directory = DIRS[key]
    found = {}
    if not directory.is_dir():
        return found
    for path in sorted(directory.glob("*.md")):
        if path.name in NOT_ASSEMBLED[key] or path.name.startswith("appendix"):
            continue
        stem = re.sub(r"^section[_-]", "", path.stem)
        pairs = PAIR.findall(stem)
        if pairs:
            for major, minor in pairs:
                found.setdefault(f"{major}.{minor}", path)
        else:
            chapter = CHAPTER.match(stem.split("_")[0])
            if chapter:
                found.setdefault(chapter.group(1), path)
    return found


def unrecognised_files():
    """Markdown in a source directory that this script would not assemble."""
    stray = []
    for key in (W1, W2, RP):
        directory = DIRS[key]
        if not directory.is_dir():
            continue
        claimed = {p.name for p in section_files(key).values()} | NOT_ASSEMBLED[key]
        for path in sorted(directory.glob("*.md")):
            if path.name not in claimed and not path.name.startswith("appendix"):
                stray.append(f"{directory.name}/{path.name}")
    return stray


def appendix_a_files():
    """(surname-key, display name, path or None) for each member, in cover-page order."""
    rows = []
    for key, name in APPENDIX_A_MEMBERS:
        matches = sorted(APPENDIX_A_DIR.glob(f"*{key}*.md")) if APPENDIX_A_DIR.is_dir() else []
        rows.append((key, name, matches[0] if matches else None))
    return rows


def assembled_text():
    """Every piece of prose that goes into the document, for the citation check."""
    paths = set()
    for key in (W1, W2, RP):
        paths.update(section_files(key).values())
    single = DIRS[RP] / "appendix_a.md"
    if single.exists():
        paths.add(single)
    paths.update(p for _, _, p in appendix_a_files() if p)
    return [p.read_text(encoding="utf-8") for p in sorted(paths)]


def manifest():
    """Rows of (section, title, owner, Linear, state) for --manifest and the cover table."""
    files = {key: section_files(key) for key in (W1, W2, RP)}
    rows = []
    for entry in SECTIONS:
        if isinstance(entry, str):
            continue
        number, title, owner, issue, key = entry
        path = files[key].get(number)
        state = f"{DIRS[key].name}/{path.name}" if path else "NOT ON MAIN"
        rows.append((number, title, owner, issue, state))
    return rows


def cover(r, note):
    centre = WD_ALIGN_PARAGRAPH.CENTER
    if note:
        r.paragraph(note, align=centre)
    r.paragraph("Department of Applied Data Science", centre, 12, True, 0)
    r.paragraph("DATA 298A  MSDA Project I", centre, 12, True, 0)
    r.paragraph("Final Project Report", centre, 16, True, 6)
    r.paragraph(TITLE, centre, 12, True, 8)
    r.paragraph("Team 2  ·  Section 11  ·  Topic 23", centre, after=0)
    r.paragraph(MEMBERS, centre, after=0)
    r.paragraph("Date of submission: " + REPORT_DATE, centre, after=0)
    r.paragraph("Repository: " + REPO, centre, 10, after=0)
    r.paragraph("Linear board: " + LINEAR, centre, 10, after=8)

    rows = [["Section", "Written by", "Linear", "Source"]]
    for number, title, owner, issue, state in manifest():
        rows.append([f"{number} {title}", owner, issue, state])
    rows.append(["Appendix A  Individual Contributions", "all five", "298-94",
                 "docs/report/appendix_a/"])
    rows.append(["Appendix B  References", "Savalia", "298-71",
                 "workbook2/references.md"])
    r.table(rows)
    r.doc.add_page_break()


def body(r):
    files = {key: section_files(key) for key in (W1, W2, RP)}
    rendered = set()
    for entry in SECTIONS:
        if isinstance(entry, str):
            r.doc.add_heading(entry, 1)
            continue
        number, title, owner, issue, key = entry
        path = files[key].get(number)
        if path is None:
            r.doc.add_heading(f"{number}  {title}", 2)
            r.paragraph(f"[PENDING: section {number} {title} is not in "
                        f"docs/{DIRS[key].name}/. Owner {owner}, Linear {issue}.]")
        elif path not in rendered:
            # A file covering two sections (2.3 and 2.4, 3.1 and 3.2, 6.1 and 6.2) carries
            # both headings itself and is rendered once, at the first of them.
            text = path.read_text(encoding="utf-8")
            if key in AUTHOR_LINE_REQUIRED and not AUTHOR_LINE.search(text):
                r.problems.append(f"docs/{DIRS[key].name}/{path.name} does not name who "
                                  "wrote it")
            r.markdown(text, path.parent)
            rendered.add(path)
    appendix_a(r)
    appendix_b(r)


def appendix_a(r):
    r.doc.add_heading("Appendix A  Individual Contributions", 1)
    single = DIRS[RP] / "appendix_a.md"
    if single.exists():
        r.markdown(single.read_text(encoding="utf-8"), single.parent, heading_offset=1)
        return
    r.paragraph("One paragraph per member on what that member personally built, with links. "
                "Assembled from docs/report/appendix_a/, one file per member.")
    for _, name, path in appendix_a_files():
        r.doc.add_heading(name, 2)
        if path is None:
            r.paragraph(f"[PENDING: Appendix A paragraph for {name} is not on main. "
                        f"Expected docs/report/appendix_a/<nn>_<surname>.md, Linear 298-94.]")
        else:
            r.markdown(path.read_text(encoding="utf-8"), path.parent, heading_offset=2)


def appendix_b(r):
    r.doc.add_heading("Appendix B  References", 1)
    if APPENDIX_B.exists():
        text = APPENDIX_B.read_text(encoding="utf-8")
        # references.md carries its own "# References" heading for the workbook; the
        # appendix heading above replaces it.
        text = re.sub(r"^#\s*References\s*$", "", text, count=1, flags=re.M)
        r.markdown(text, APPENDIX_B.parent, heading_offset=1)
    else:
        r.paragraph("[PENDING: docs/workbook2/references.md is not on main]")


def build(out=DEFAULT_OUT, final=False):
    """Assemble the report and return the list of open problems."""
    # A first pass counts what is open, so the cover of the real pass can say how many.
    probe = Renderer(new_document())
    body(probe)
    if APPENDIX_B.exists():
        for missing in missing_references(assembled_text(),
                                          APPENDIX_B.read_text(encoding="utf-8")):
            probe.problems.append(f"cited but not in Appendix B: {missing}")
    problems = list(probe.problems)

    if final and problems:
        return problems

    r = Renderer(new_document())
    note = ""
    if problems:
        note = (f"[PENDING: DRAFT, NOT FOR SUBMISSION. {len(problems)} open items; "
                "each is highlighted below.]")
    cover(r, note)
    body(r)
    out = Path(out)
    out.parent.mkdir(parents=True, exist_ok=True)
    r.doc.save(out)
    return problems


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--out", type=Path, default=DEFAULT_OUT)
    ap.add_argument("--final", action="store_true",
                    help="refuse to write the file while anything is still open")
    ap.add_argument("--manifest", action="store_true",
                    help="print which section comes from which file, and exit")
    args = ap.parse_args(argv)

    if args.manifest:
        print(f"{'§':6s} {'title':44s} {'owner':12s} {'Linear':9s} source")
        print("-" * 104)
        for number, title, owner, issue, state in manifest():
            print(f"{number:6s} {title:44s} {owner:12s} {issue:9s} {state}")
        for _, name, path in appendix_a_files():
            source = f"docs/report/appendix_a/{path.name}" if path else "NOT ON MAIN"
            print(f"{'A':6s} {name:44s} {'self':12s} {'298-94':9s} {source}")
        print(f"{'B':6s} {'References':44s} {'Savalia':12s} {'298-71':9s} "
              f"{'workbook2/references.md' if APPENDIX_B.exists() else 'NOT ON MAIN'}")
        return 0

    problems = build(args.out, args.final)
    for name in unrecognised_files():
        print(f"warning: docs/{name} is not assembled; name it section_N_M.md or add it to "
              "NOT_ASSEMBLED", file=sys.stderr)
    for problem in problems:
        print("open:", problem)
    if args.final and problems:
        print(f"refusing to write {args.out}: {len(problems)} open items", file=sys.stderr)
        return 1
    print(f"wrote {args.out} ({len(problems)} open items)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
