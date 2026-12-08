Linear **298-94**. Written by Singh, Prakhar Kumar, from a first draft by Waghmare, Sarvesh
compiled from the Linear and Git record; confirmed and amended by Singh on 7 December 2026.

I built the scaffolding the rest of the team worked inside. Before any modelling started I
created the shared GitHub repository and configured the Linear workspace — admins, cycles,
labels and estimates (**298-27**, **298-28**) — and pinned the Python environment with
experiment logging so that runs were recorded from the first week rather than retrofitted
(**298-26**, PR
[#3](https://github.com/298A-Team-2-Topic-23/Low-Resource-and-Code-Switched-Language-Systems/pull/3)).
Under **298-37** I wrote Workbook 1 sections 2.3 and 2.4, the resources and schedule, including
the compute budget and the Gantt and PERT figures generated from one task list rather than drawn
by hand (PR
[#17](https://github.com/298A-Team-2-Topic-23/Low-Resource-and-Code-Switched-Language-Systems/pull/17)).
Under **298-67** I wrote Workbook 2 section 4.2, Model Supports, with the platform architecture
and ML data-flow diagrams (`reports/figures/fig4_2_1_platform.png`,
`fig4_2_2_ml_dataflow.png`, `fig4_2_3_components.png`) that section 5.1 of this report builds on.
Two pieces of project control are mine. Under **298-72** I resolved the compute-budget conflict —
177 estimated hours against a 145-hour cap — by re-planning the arms to 154 against a revised 165
cap with an 11-hour reserve, which is the table section 8.3 still runs on; and under **298-73** I
introduced the experiment-run contract, so every training and scoring run writes a `run.json`
carrying seed, commit, GPU-hours and data SHA (`common/run_contract.py`). Under **298-40** and
**298-85** I rehearsed the demo twice from a fresh clone and committed the evidence
(`reports/rehearsals/2026-10-07/`, `reports/rehearsals/2026-11-11/`, `docs/demo_runbook.md`,
PR [#20](https://github.com/298A-Team-2-Topic-23/Low-Resource-and-Code-Switched-Language-Systems/pull/20));
the first of those rehearsals found that the demo overwrote committed evidence, which was fixed
before it could reach a graded artifact. The one I would raise myself is **298-45**: after
Progress Report 1 claimed work that was not done, I reset the falsely-Done issues to their true
state before Progress Report 2, which is the discipline this project has needed repeatedly since.

**What I did not finish.** **298-56** was marked Done, but the prototype is not cloud-deployed:
`scripts/serve_demo.py` serves `http://127.0.0.1:8000` on the presenting laptop and prints that
298-56 remains open on startup. Section 5.2 of this report states that position rather than
implying a deployment, and I have reopened the issue for 298B. **298-60**, branch protection
and the review rotation, closed late: it was due 12 November and much of the term's work merged without
review, including commits straight to `main`. The review rotation and Definition of Done are in
`CONTRIBUTING.md` (written by Waghmare under the same issue), and I enabled branch protection on
`main` on 7 December, after the final report merge, so every later change needs a reviewed pull
request.

| | |
|---|---|
| Linear issues closed | 298-26, 298-27, 298-28, 298-37, 298-40, 298-45, 298-48, 298-60, 298-67, 298-72, 298-73, 298-85, 298-97 |
| Linear issues open at submission | 298-56 (reopened, local only, moved to 298B), 298-10, 298-51 |
| Labels worked | infra, writing |
| Key PRs | [#3](https://github.com/298A-Team-2-Topic-23/Low-Resource-and-Code-Switched-Language-Systems/pull/3), [#17](https://github.com/298A-Team-2-Topic-23/Low-Resource-and-Code-Switched-Language-Systems/pull/17), [#20](https://github.com/298A-Team-2-Topic-23/Low-Resource-and-Code-Switched-Language-Systems/pull/20) |
| GPU-hours I spent | 0 — the budget, the run contract and the rehearsals are all CPU work |
