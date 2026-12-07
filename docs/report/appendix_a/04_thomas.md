Linear **298-94**. **Authors:** drafted by Waghmare, Sarvesh on 7 December 2026 from the Linear
and Git record, for **Thomas Lnu, Shibin Biji** to confirm, amend or replace before submission.
The work described below is Thomas's; the wording is not yet his. To adopt it, replace this
paragraph with `Linear **298-94**. Written by Thomas Lnu, Shibin Biji.`

I built the measurement side of this project: the harness every number in section 6 comes out of,
and the rules that decide what those numbers are allowed to mean. Under **298-14** I wrote the
one-command evaluation harness with chrF++, BLEU, ROUGE-L, WER and the code-switching penalty
(PR [#1](https://github.com/298A-Team-2-Topic-23/Low-Resource-and-Code-Switched-Language-Systems/pull/1)),
and under **298-23** added normalised chrF++ driven by the spelling-variant lexicon, which is the
metric the whole orthographic-variance hypothesis is tested with. Under **298-59** I added
bootstrap resampling so differences carry intervals rather than being quoted as point estimates
(PR [#44](https://github.com/298A-Team-2-Topic-23/Low-Resource-and-Code-Switched-Language-Systems/pull/44)),
and under **298-79** I wrote the paired-bootstrap comparison across the ablation ladder **with the
gate written before any arm ran** — `DECISION_RULE` in `evaluation/run_eval.py`, where
`meets_success_bar` returns `None` at a single seed so no one-seed arm can be awarded a verdict
by accident (PR [#55](https://github.com/298A-Team-2-Topic-23/Low-Resource-and-Code-Switched-Language-Systems/pull/55)).
The work I would defend first is **298-78**: I audited my own normalisation rules, found they were
corrupting forms rather than collapsing them, fixed them and reported the real group collapse
instead of the flattering number. Under **298-44** I ran the data pipeline on the real HinGE
corpus and wrote the demo notebook
(PR [#21](https://github.com/298A-Team-2-Topic-23/Low-Resource-and-Code-Switched-Language-Systems/pull/21)),
and under **298-81** turned it into one command from source to warehouse with a run report
(PR [#81](https://github.com/298A-Team-2-Topic-23/Low-Resource-and-Code-Switched-Language-Systems/pull/81)).
In writing I own Workbook 2 sections **3.3** and **3.4** (**298-63**) and **4.4** Model Evaluation
Methods (**298-68**), which committed the metrics before any results existed, and Workbook 1
section **1.2** requirements with its numeric success criteria (**298-33**) and the references,
checklist and self-assessment (**298-41**).

**What I did not finish.** The mBART baseline (**298-52**) was never run: I rebuilt the recipe
from the paper and left it ready for a GPU
(PR [#45](https://github.com/298A-Team-2-Topic-23/Low-Resource-and-Code-Switched-Language-Systems/pull/45)),
but no hours were ever scheduled against it and section 4.6 reports it as a documented
non-reproduction. Sections **4.6**, **6.1/6.2** and **6.3** report my issues (**298-91**,
**298-92**, **298-83**) but were **drafted by Waghmare from committed artifacts** on 6 December
with the report due; each names him as author and me as owner, and each is awaiting my review. I
have not claimed that prose as my writing.

**One record-keeping note.** The two commits that landed the evaluation harness on 25 September
(`0ac53f8`, `3e9ce8a`) carry `Claude <noreply@anthropic.com>` as their Git author rather than
mine, so the harness does not appear under my name in `git shortlog`. PR
[#1](https://github.com/298A-Team-2-Topic-23/Low-Resource-and-Code-Switched-Language-Systems/pull/1)
and Linear **298-14** are the correct record.

| | |
|---|---|
| Linear issues closed | 298-14, 298-23, 298-33, 298-41, 298-44, 298-59, 298-63, 298-68, 298-78, 298-79, 298-81, 298-83, 298-91, 298-92 |
| Linear issues open at submission | 298-52 (recipe ready, never given a GPU) |
| Labels worked | eval, writing, data |
| Key PRs | [#1](https://github.com/298A-Team-2-Topic-23/Low-Resource-and-Code-Switched-Language-Systems/pull/1), [#21](https://github.com/298A-Team-2-Topic-23/Low-Resource-and-Code-Switched-Language-Systems/pull/21), [#42](https://github.com/298A-Team-2-Topic-23/Low-Resource-and-Code-Switched-Language-Systems/pull/42), [#43](https://github.com/298A-Team-2-Topic-23/Low-Resource-and-Code-Switched-Language-Systems/pull/43), [#44](https://github.com/298A-Team-2-Topic-23/Low-Resource-and-Code-Switched-Language-Systems/pull/44), [#45](https://github.com/298A-Team-2-Topic-23/Low-Resource-and-Code-Switched-Language-Systems/pull/45), [#55](https://github.com/298A-Team-2-Topic-23/Low-Resource-and-Code-Switched-Language-Systems/pull/55), [#81](https://github.com/298A-Team-2-Topic-23/Low-Resource-and-Code-Switched-Language-Systems/pull/81) |
| GPU-hours I spent | 0 — the harness, the bootstrap and the decision rule are all CPU work |
