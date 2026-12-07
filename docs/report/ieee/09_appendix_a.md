**Code and data availability.** All code, the frozen split manifest, scored runs
and generated figures are in the project repository linked on the title page.
Raw corpora are not committed; `scripts/fetch_data.py` retrieves each source and
verifies its SHA-256 against `data/raw/MANIFEST.json`. The repository is private
until the end of 298B; the instructor and ISA have access.

The Linear record, the Git history and the demo agree. Individual grades can
differ inside one team.

## A. Savalia, Jenil Sanjaybhai

I built the project's evaluation rules and assembled two of its submitted
documents. The work I would point to first is filed under 298-74, whose title
does not describe it: **I replaced the project's primary metric.** Running the
tokenizer study on 12/01, I found the English source, submitted untouched,
scoring 62.15 raw chrF++ — above every system and above a human translator. I
wrote and registered chrF++_hi in response: the masking rule in
`evaluation/run_eval.py` with the tests that pin it, and a validity rule
committed before any system was scored on the new metric. I pre-registered the
ablation hypothesis before the run that judged it, hardened the ablation
notebook so a dropped Colab runtime resumes with generations kept, ran its seven
arms on an L4, and banked the result with its 15 hypothesis files and the two
defects my own audit found. Those kept files are why §IV-E and §VI-E can quote
M2 on the current metric at all, since the 11/11 generations were lost. Under
298-84 I pre-registered the error-analysis codebook and its blind coding tool
before any real output existed, and §VI-D is the failure study run under it. I
wrote Workbook 2 §4.1 and `analysis/variant_cost_hinge.py`, assembled Workbook 2,
and wrote Workbook 1 §1.1 and the annotation guidelines with the 50-item pilot.
**What I did not finish:** the 800-item gold set stands at zero items and the
agreement study that depends on it has a registered protocol and no data. Both
move to 298B.

!TABLE Savalia — Contribution Record
| | |
|---|---|
| Issues closed | 298-12, 298-32, 298-66, 298-71 |
| Open at submission | 298-74, 298-84; 298-21, 298-55, 298-80 → 298B |
| Labels | eval, writing, data |
| Key PRs | #6, #12, #38, #39, #52, #53, #54, #70, #71, #74, #77 |
| GPU-hours | **13.339** of 15.441 |

## B. Shevkar, Yash

I owned the data layer end to end: re-deriving the source-disjoint HinGE splits
and showing the released HinglishEval splits overlap **78.1%**; the four-stage
pipeline as one command; the SQLite warehouse, demo queries and pipeline
monitor; the Samanantar contamination check that found **13.7%** of HinGE test
sources in one shard, and the real-corpus code-mix batch gated on that check;
the HinGE 4,799 vs 4,803 reference-count reconciliation; the November
reproducibility audit and 298B hand-off plus the December re-audit and plan; and
Workbook 2 §3.5 and §4.3.

!TABLE Shevkar — Contribution Record
| | |
|---|---|
| Issues closed | 298-11, 298-20, 298-35, 298-38, 298-58, 298-64, 298-69, 298-70, 298-76, 298-77, 298-86, 298-99, 298-100 |
| Labels | data, infra, writing |
| Key PRs | #5, #26, #37, #46, #47, #48, #49, #80 |
| GPU-hours | 0 — data layer, audits and hand-off are CPU work |

## C. Singh, Prakhar Kumar

*Drafted from the Linear and Git record pending this member's confirmation.*

I built the scaffolding the rest of the team worked inside: the shared
repository and the Linear workspace with its cycles, labels and estimates, and
the pinned Python environment with experiment logging from the first week. I
wrote Workbook 1 §2.3 and §2.4 — resources and schedule, including the compute
budget and the Gantt and PERT figures generated from one task list — and
Workbook 2 §4.2 with the platform and ML data-flow diagrams §V builds on. Two
pieces of project control are mine: I resolved the compute-budget conflict of
177 estimated hours against a 145-hour cap by re-planning to 154 against a
revised 165 with an 11-hour reserve, which is the table §VIII still runs on;
and I introduced the experiment-run contract so every run writes a `run.json`.
I rehearsed the demo twice from a fresh clone and committed the evidence; the
first rehearsal found that the demo overwrote committed evidence, fixed before
it reached a graded artifact. The one I would raise myself is 298-45: after
Progress Report 1 claimed work that was not done, I reset the falsely-Done
issues to their true state. **What I did not finish:** the cloud deployment is
marked Done but the prototype is local only (§V-B), and branch protection with
the review rotation was still open at submission.

!TABLE Singh — Contribution Record
| | |
|---|---|
| Issues closed | 298-26, 298-27, 298-28, 298-37, 298-40, 298-45, 298-48, 298-67, 298-72, 298-73, 298-85 |
| Open at submission | 298-56, 298-60, 298-10, 298-51, 298-97 |
| Labels | infra, writing |
| Key PRs | #3, #17, #20 |
| GPU-hours | 0 — budget, run contract and rehearsals are CPU work |

## D. Thomas Lnu, Shibin Biji

*Drafted from the Linear and Git record pending this member's confirmation.*

I built the measurement side: the harness every number in §VI comes out of, and
the rules deciding what those numbers may mean. I wrote the one-command
evaluation harness with chrF++, BLEU, ROUGE-L, WER and the code-switching
penalty, and added normalised chrF++ driven by the spelling-variant lexicon —
the metric the orthographic-variance hypothesis is tested with. I added
bootstrap resampling so differences carry intervals, and wrote the paired
bootstrap across the ablation ladder **with the gate written before any arm
ran**, including the rule that returns `None` at a single seed so no one-seed
arm can be awarded a verdict. The work I would defend first is 298-78: I
audited my own normalisation rules, found they were corrupting forms rather than
collapsing them, fixed them and reported the real group collapse instead of the
flattering number. I ran the pipeline on the real HinGE corpus and turned it
into one command from source to warehouse. In writing I own Workbook 2 §3.3,
§3.4 and §4.4 — which committed the metrics before any results existed — and
Workbook 1 §1.2 with its numeric success criteria. **What I did not finish:**
the mBART baseline was never run; I rebuilt the recipe from the paper and left
it ready for a GPU, but no hours were scheduled (§IV-F). §IV-F, §VI-A and §VI-C
report my issues but were drafted by Waghmare from committed artifacts with the
report due; each names him as author and me as owner, and I have not claimed
that prose as my writing.

!TABLE Thomas Lnu — Contribution Record
| | |
|---|---|
| Issues closed | 298-14, 298-23, 298-33, 298-41, 298-44, 298-59, 298-63, 298-68, 298-78, 298-79, 298-81, 298-83, 298-91, 298-92 |
| Open at submission | 298-52 |
| Labels | eval, writing, data |
| Key PRs | #1, #21, #42, #43, #44, #45, #55, #81 |
| GPU-hours | 0 — harness, bootstrap and decision rule are CPU work |

## E. Waghmare, Sarvesh

I built and ran the project's trained model and the evidence around it. I took
M1 and M2 from a path that had never touched a GPU to three-seed results on an
A100: `models/train_qlora.py` is the QLoRA recipe as §IV-A fixes it, and the
comparison report records both runs that produced it — including the laptop run
whose conclusion the A100 run overturned. Keeping the overturned run rather than
deleting it is the part I would defend: the disagreement between the two metric
families is the project's most defensible finding, and it exists only because
the losing run was kept. I fixed a TSV reader silently dropping 212 records of
real data, loaded the warehouse, and put the pipeline on nightly CI that
re-verifies the split hashes; the same work exposed two defects my own tests had
hidden. I wrote Workbook 2 §3.6, where the traceability audit I added found 25
of 51 claims not matching their artifact and I corrected the claims rather than
the audit, and §3.1/§3.2. For this report I wrote §IV-E, §V and §VI-E,
`scripts/copy_rate.py` with the test that pins its rule, and the two assemblers
— the one that produced this document and refuses to write a submission copy
while any section is open, and the board-versus-repository reconciliation in
§VII.

!TABLE Waghmare — Contribution Record
| | |
|---|---|
| Issues closed | 298-53, 298-54, 298-57, 298-62, 298-65, 298-70, 298-75, 298-87, 298-88, 298-89, 298-94, 298-97 |
| Labels | model, infra, data, writing, eval |
| Key PRs | #27, #35, #64, #65, #66, #68, #79, #82, #85, #86 |
| GPU-hours | **1.508** — the whole reported A100 session |
