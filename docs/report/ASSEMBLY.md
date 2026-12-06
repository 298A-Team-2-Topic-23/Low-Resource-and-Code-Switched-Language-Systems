# Assembling the final report

Linear **298-89**. Owner: Waghmare. This file is a working note and is not part of the document.

```bash
pip install -r requirements-report.txt
python scripts/build_final_report.py --manifest   # which section comes from which file
python scripts/build_final_report.py              # draft, lists everything still open
python scripts/build_final_report.py --final      # refuses to write while anything is open
```

Output: `reports/final/T2_Final_Report.docx`.

`requirements-report.txt` is **not** in the README's install block — the November
reproducibility audit raised that (`reports/audit/reproducibility_2026-11-09.md`, row 26) and it
is still true, so install it explicitly or the builder fails with `No module named 'docx'`.

## Where each section comes from

| Sections | Directory | Status |
|---|---|---|
| 1.1–2.4 | `docs/workbook1/` | submitted 7 October, **do not edit** — revisions go in the carry-forward table |
| 3.1–4.4 | `docs/workbook2/` | submitted 11 November, **do not edit** |
| 4.5–8 | `docs/report/` | written for this report |
| Appendix A | `docs/report/appendix_a/` | one file per member — see the README there |
| Appendix B | `docs/workbook2/references.md` | reused |

**Landing a section:** commit `docs/report/section_N_M.md`. One file may cover two consecutive
sections (`section_6_1_6_2.md`), in which case it carries both headings itself. Chapters 7 and 8
are `section_7.md` and `section_8.md`. Start the file with its own `# N.M Title` heading and a
line naming who wrote it, as the Workbook 2 sections do:

    # 6.1 Evaluation Harness

    Linear **298-92**. Written by Thomas Lnu, Shibin Biji.

The builder reports a section that is not on main as a highlighted `[PENDING]` line **naming its
owner and Linear issue**, and still writes the draft — so you can see where your section goes
before you have written it, and the draft is reviewable while sections are outstanding.

## What `--final` refuses to write over

1. any section not on main
2. any `[PENDING: ...]` written into the Markdown by hand
3. a section in `docs/report/` or `docs/workbook2/` that does not name who wrote it
4. an in-text citation with no matching entry in Appendix B
5. a `mermaid` code block, which cannot render in Word — commit it as a generated figure
6. a missing figure path
7. any of the five Appendix A paragraphs missing

Workbook 1 is exempt from (3): three of its files carry no author line, they were submitted in
October, and their authorship is in the cover table. Editing submitted work to satisfy a check
added in December would be the wrong fix.

## Before upload

1. **§1.3 Project Deliverables has no Markdown source.** It exists only in the submitted
   Workbook 1 `.docx`; there is no file for it in `docs/workbook1/`. Either paste it into
   `docs/workbook1/section_1_3.md` or decide deliberately that the final report omits it.
   `--final` will refuse until one of those happens. This is the one gap the assembler found
   that nobody had recorded.
2. **Check the section order against the final-report template**, as Workbook 2's note says of
   Template 5. The order in `SECTIONS` comes from the template quoted in the briefs.
3. **Read the whole thing once, by somebody who did not write it.** Eight chapters from five
   authors across three documents; the seams are where the marks go.
4. **Re-sort Appendix B** after any section adds a source, and check every new citation is a work
   a member has actually read — §1.5 commits to that.
5. **Confirm the figures rendered.** The builder flags a missing path but cannot tell you a
   figure is stale.

## After upload

Keep 298-89 open until the submission is confirmed. The closing evidence is the Canvas receipt.
