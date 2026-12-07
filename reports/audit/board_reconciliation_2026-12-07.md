# Board-versus-repository reconciliation, 7 December 2026

Linear **298-88**. Performed by Waghmare, Sarvesh, against `main` at `08746b8`, on the morning
the final report is due.

Eight issues were moved to Done between 2026-12-06 and 08:31 on 2026-12-07. This pass checks each
one against the artifact it claims, using the repository as the only evidence. It exists because
the template makes the board part of the submission — *"the Linear record, the Git history and the
demo should agree"* — and a reader who opens the board tonight sees eight green rows.

> **The report text is not affected.** Every report and workbook source already states the true
> figures: `0 of 800` in §6.5, §7, §8, Workbook 1 §2.1 and §1.2, and Workbook 2 `carry_forward`;
> *"the overlap sheet is generated and not yet coded"* in §6.4.7; and the `[PENDING]` line at the
> head of §6.4. Savalia's own Appendix A paragraph says the gold set *"stands at zero items"*.
> Workbook 1's checklist even carries the row `| 298-21 Gold set | Done | header row and 0 of 800 |`.
> **The prose has been honest throughout; only the board drifted.** Nothing in this reconciliation
> changes a number in the report.

## Result in one table

Three of the eight are now true. Five were not, and the board has been corrected to match.

| Issue | Claimed | Verified state | Evidence | Board now |
|---|---|---|---|---|
| **298-91** §4.6 | Done 08:04 | **True** | `docs/report/section_4_6.md` on `main` | Done — stands |
| **298-92** §6.1/6.2 | Done 08:04 | **True** | `docs/report/section_6_1_6_2.md` on `main` | Done — stands |
| **298-83** §6.3 | Done 08:04 | **True** | `docs/report/section_6_3.md` on `main` | Done — stands |
| **298-94** Appendix A, "all five members" | Done 08:31, due 12-06 | **2 of 5** | `docs/report/appendix_a/` holds `01_savalia.md`, `05_waghmare.md` | **Todo** |
| **298-21** "Author **800**-item gold set" | Done 08:30 | **0 of 800** | `data/goldtestset/gold_set.csv` is 77 bytes: one header line, no data rows | **Backlog**, 298B |
| **298-55** gold set, first 200 items | Done 12-06 | **0 of 200** | same file | **Backlog**, 298B |
| **298-80** gold-set Krippendorff alpha | Done 08:26 | **cannot start** | needs 100 items drawn from the gold set's first 200; the set holds 0 | **Backlog**, 298B |
| **298-84** error analysis, "150 outputs" | Done 08:31, due 12-02 | **100 coded; overlap 0 of 30** | `coding_sheet.csv` 100 rows, all coded; `coding_sheet_overlap.csv` 30 rows, **0** coded. The 150 assumed M3/M4, never trained | **In Progress** |

Three of the five were marked Done on work that the repository shows was never started, and two on
work that is real but unfinished. None of the five is a case of an artifact that exists and was
missed.

## Why the three that stand became true after they were marked

298-91, 298-92 and 298-83 were marked Done at 08:04 while the sections sat in an **open** pull
request. They became true at `08746b8`, when PR #85 merged. The marking was premature rather than
wrong, and it is recorded here because the gap — Done on the board, absent from `main` — is the
same failure mode as the other five, and would have been a defect if the PR had not merged.

## 298-84 is the one with real work behind it

This is not an empty claim and is not treated as one. One hundred outputs are coded, blind, with a
key opened only by `summarise`; §6.4's findings rest on them and stand. It is In Progress, not
Todo, and only one acceptance criterion is outstanding: the codebook's **second coder on 30 rows**,
which `coding_sheet_overlap.csv` shows at 0 coded and `summary.json` reports as uncoded.

**The issue's "150" was unreachable by construction, and the sheet's 100 is correct.** The sample
was specified as *"50 outputs each from M2, M3 and M4"*. **M3 and M4 were never trained** — §7
carries the row `| M3 / Control A / Control B / M4 never trained |` — so two of the three arms the
sample draws from do not exist. §6.4's amendment note records the consequence: M1 and M2 were
chosen on 6 December. 50 + 50 is the largest sample this project could draw, not a shortfall of 50
rows. The fix is to amend the target to 100 on M1/M2 citing the untrained arms, **not** to code 50
more rows from a system that was never built.

`summary.json` carries `"complete": true`, which is the likely source of the Done. That flag means
the primary sheet has no uncoded row; it does not mean agreement was computed. The same file says
the agreement is missing two lines further down.

## 298-80 cannot be started, which is a stronger statement than "not done"

The issue requires two annotators to independently write Hinglish for 100 items *"drawn at random
from the first 200"* of the gold set. The gold set holds **0** items, so there is nothing to draw
from. It is blocked behind 298-21 / 298-55 rather than merely unfinished.

Two distinct agreement measurements are unmeasured in this project, and they are easy to conflate
— I conflated them on the first pass of this reconciliation and corrected it on the issue:

| | 298-80 | 298-84 |
|---|---|---|
| What is doubled | gold-set items, written twice by two annotators | error-analysis rows, coded twice |
| Sheet | gold set — 0 items, does not exist yet | `coding_sheet_overlap.csv`, 30 rows, 0 coded |
| Blocked on | gold-set authoring | a second coder |

`summary.json`'s `"agreement": "overlap sheet not yet coded"` is evidence for the second column
only.

## What is actually blocking the submission

`python3 scripts/build_final_report.py --manifest` reports **7 open items** at `08746b8`: §1.3 and
§5.1–5.3, all Singh, plus three Appendix A paragraphs. The suite is green at **413 passed, 5
skipped**.

Only one of the five corrected issues is in that list, and it is not a 298B item:

**298-94 — three Appendix A paragraphs are missing**, and `--final` refuses to write the submission
copy without all five. Needed, one short paragraph and a three-row table each, per
`docs/report/appendix_a/README.md`:

| File | Member |
|---|---|
| `02_shevkar.md` | Shevkar, Yash |
| `03_singh.md` | Singh, Prakhar Kumar |
| `04_thomas.md` | Thomas Lnu, Shibin Biji |

Nobody else can write these. The template's instruction is *"Do not describe what the team did"* —
it is each member's account of their own work, so a stand-in paragraph written by another member
would be both wrong and unmarkable.

The other four are gold-set and agreement work that §7 and §8 already place in 298B. Moving them
to Backlog aligns the board with the report; it does not change the scope of what is being
submitted.

## Why this was corrected rather than left

The honest board is the cheaper one. §7 reports the gold set at 0 of 800 and §6.4 reports the
agreement as unmeasured; had the board stayed green, a grader comparing the two would have found
the report contradicting the team's own record, and the report is the document that is right. The
correction removes the contradiction in the direction of the evidence.

This is the fourth instance of the pattern **298-45** was raised to fix, after `298-74` and
`298-15` / `298-16`. The recurrence is the finding, not any one issue: nothing in the workflow
checks a Done against an artifact. A `make presubmit` target that runs
`python scripts/build_final_report.py --manifest` and fails on a Done issue whose section is
missing would have caught all five, and is the suggested 298B fix (it also closes the missing
`presubmit` target that both reproducibility audits flag).

## Method

- `git fetch` and `git pull`; state read at `08746b8`.
- Each claim checked against the file it names, not against another document's summary of it.
- Byte and row counts taken directly: `wc -c`, `csv.DictReader` over the coding sheets counting
  rows whose `codes` field is non-empty.
- Linear read through the API; the five corrections were made with a comment on each issue naming
  the artifact checked and the line that disproves the claim.
- No report figure was changed by this pass, and no section text was edited.

## Not covered

- Whether the 100 coded rows are coded *well*. This pass counts rows; §6.4.7 states the
  single-coder limit itself.
- The three issues still open against Singh (§1.3, §5.1–5.3) and the two long-overdue
  infrastructure issues (298-60, 298-51, 298-10). They are correctly Todo or In Progress and were
  not part of the Done wave.
- 298-95 and 298-96, which are stale in the other direction: both still Todo although Shevkar
  completed that work under 298-99 and 298-100. Flagged, not changed.
