Linear **298-94**. Written by Waghmare, Sarvesh.

I built and ran the project's trained model and the evidence around it. Under **298-53** and
**298-54** I took M1 and M2 from a path that had never touched a GPU to three-seed results on
an A100: `models/train_qlora.py` is the QLoRA recipe as §4.1 fixed it — NF4 double
quantisation, rank 32, alpha 64, all seven linear projections, loss masked to the completion —
and `reports/m1_m2_comparison.md` reports both runs that produced it, including the laptop run
whose conclusion the A100 run overturned (`2ced95a`, `6727a11`, `50d4972`, PRs
[#27](https://github.com/298A-Team-2-Topic-23/Low-Resource-and-Code-Switched-Language-Systems/pull/27)).
Keeping the overturned run in the document rather than deleting it is the part I would defend:
the disagreement between the two metric families is the project's most defensible finding, and
it only exists because the losing run was kept. Under **298-70** I fixed a TSV reader that was
silently dropping 212 records of real data, loaded the warehouse, and put the pipeline on
nightly CI that re-verifies the split hashes (`4986da1`, `bd25d12`, `27bdf8f`); the same issue
produced two defects my own tests had hidden — a `statistics.correlation` call that broke
Python 3.9 clone-and-run, and a pyarrow guard I had written to check a version *after*
importing the library, so the suite still segfaulted after passing (`d302b5c`, `619348e`,
PRs [#64](https://github.com/298A-Team-2-Topic-23/Low-Resource-and-Code-Switched-Language-Systems/pull/64),
[#65](https://github.com/298A-Team-2-Topic-23/Low-Resource-and-Code-Switched-Language-Systems/pull/65)).
I wrote Workbook 2 **§3.6** Data Statistics under **298-62/298-65**, where the traceability
audit I added found 25 of 51 claims not matching their artifact and I corrected the claims
rather than the audit (`f96e700`), and **§3.1/§3.2** under **298-57** (`2df252d`, PR
[#68](https://github.com/298A-Team-2-Topic-23/Low-Resource-and-Code-Switched-Language-Systems/pull/68)).
Under **298-75** I closed two gap-register rows that had stopped being true. For this report I
wrote **§4.5** (298-87), **§6.5** (298-88), `scripts/copy_rate.py` with the test that pins its
rule, and `scripts/build_final_report.py` (298-89), the assembler that produced the document
you are reading and that refuses to write a submission copy while any section is open.

| | |
|---|---|
| Linear issues closed | 298-53, 298-54, 298-57, 298-62, 298-65, 298-70, 298-75, 298-87, 298-88, 298-89 |
| Labels worked | model, infra, data, writing, eval |
| Key PRs | [#27](https://github.com/298A-Team-2-Topic-23/Low-Resource-and-Code-Switched-Language-Systems/pull/27), [#35](https://github.com/298A-Team-2-Topic-23/Low-Resource-and-Code-Switched-Language-Systems/pull/35), [#64](https://github.com/298A-Team-2-Topic-23/Low-Resource-and-Code-Switched-Language-Systems/pull/64), [#65](https://github.com/298A-Team-2-Topic-23/Low-Resource-and-Code-Switched-Language-Systems/pull/65), [#66](https://github.com/298A-Team-2-Topic-23/Low-Resource-and-Code-Switched-Language-Systems/pull/66), [#68](https://github.com/298A-Team-2-Topic-23/Low-Resource-and-Code-Switched-Language-Systems/pull/68) |
| GPU-hours I spent | 1.508 of the project's 15.441 — the whole reported A100 session |
