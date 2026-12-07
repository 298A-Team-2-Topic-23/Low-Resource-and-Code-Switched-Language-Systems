# Contributing

Linear **298-60**. Written by Waghmare, Sarvesh, 7 December 2026.

This file records how work is accepted into `main`. It exists because Progress Report 1 claimed a
review process that was not in place, which is the finding the ISA recorded against us.

## Definition of Done

**An issue closes only with a linked artifact.** Not a description of an artifact, not a branch,
not a plan — a thing another person can open. Any one of these counts:

- a merged pull request,
- a dataset version (a manifest entry with its SHA-256),
- a run URL or a committed `run.json` under `runs/`,
- a generated report under `reports/` or `results/`.

If the artifact does not exist, the issue is not Done. Moving it to Done anyway is the specific
failure this project has repeated four times — see `reports/audit/board_reconciliation_2026-12-07.md`,
and **298-45**, which was raised in October to stop it.

**Check before you close.** For a report section:

```
python3 scripts/build_final_report.py --manifest
```

A section the manifest reports as `NOT ON MAIN` is not Done, whatever the board says.

## Review

- One approving review from a **non-author** before merge.
- Approvals are dismissed when new commits are pushed.
- The author does not merge their own pull request without that approval.

**Rotation.** Reviewer is the next person in cover-page order who is not the author:
Savalia → Shevkar → Singh → Thomas Lnu → Waghmare → Savalia. If that person has not responded
within four hours, the next in the rotation may review instead; say in the pull request that you
rotated, so the record shows why.

**What a review must check**, at minimum: that the stated artifact exists, that numbers quoted in
prose match the file they cite, and that nothing claims a result the repository cannot produce.

## Commits and pull requests

- Reference the issue: `Refs 298-NN:` or `Closes 298-NN:` as the first words of the subject.
- One logical change per pull request. If the title needs "and", consider two.
- Say what you measured, not what you intend. A pull request body that cites a file and a number
  is reviewable; one that describes an approach is not.
- **Do not add co-author or generated-by attribution lines** to commits or pull request bodies.
- Never write a bare `@name` in a pull request or issue unless you mean to notify that exact
  GitHub account. Put roles and placeholders in backticks.

## Tests

`python3 -m pytest -q` must pass before you open a pull request. At the time of writing that is
**413 passed, 5 skipped**. A new rule in code gets a test that pins it, in the same pull request.

## Branch naming

`<firstname>/<issue>-<short-slug>`, for example `sarvesh/298-97-section-5`.

## What not to commit

- Anything under `reports/final/*.docx` (gitignored; the assembler regenerates it).
- Model weights, `data/raw/`, or anything a script can fetch.
- Credentials of any kind.

After running a demo, check `git status` before committing: the demo used to overwrite committed
evidence under `reports/`, and the fix is in the Makefile rather than in your habits.
