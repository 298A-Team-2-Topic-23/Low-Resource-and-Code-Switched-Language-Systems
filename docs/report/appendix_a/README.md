One file per member, assembled into Appendix A by `scripts/build_final_report.py`.

Name your file `<nn>_<surname>.md` using the cover-page order:

| | |
|---|---|
| `01_savalia.md` | Savalia, Jenil Sanjaybhai |
| `02_shevkar.md` | Shevkar, Yash |
| `03_singh.md` | Singh, Prakhar Kumar |
| `04_thomas.md` | Thomas Lnu, Shibin Biji |
| `05_waghmare.md` | Waghmare, Sarvesh |

One file each, so five people never edit the same file and nobody waits on a merge.

**What goes in it.** One paragraph on what **you personally** built, with links to the issues,
PRs or commits that prove it. The template is explicit: *"Do not describe what the team did."*
Then the three-row table — Linear issues closed, labels worked, key PR or commit links.

Start the file with `Linear **298-94**. Written by <Surname, Name>.` — the builder checks for
that line and reports a file without one as an open item. Do not add a Markdown heading; the
builder writes your name as the heading.

A member with no file here is listed by name as an open item, so `--final` will refuse to write
the submission copy until all five are in. Check with:

    python scripts/build_final_report.py --manifest
