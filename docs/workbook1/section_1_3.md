# 1.3 Project Deliverables

**Source:** Workbook 1, submitted 7 October 2026 (`T2.A4.docx`), written by Savalia, Jenil
Sanjaybhai. **Markdown source added 7 December 2026 by Waghmare, Sarvesh** under Linear
**298-97**, because this was the one section of the report with no Markdown source anywhere in
the repository and the assembler refuses to write a submission copy without it
(`docs/report/ASSEMBLY.md`).

The table is the October plan as submitted. **The final column is new** and states where each
deliverable actually stands on 7 December, because a deliverables table in a final report that
still reads "planned" is not a deliverables table. Nothing in the October columns has been
edited.

Reports go to Canvas; technical deliverables live in the repository and were demonstrated at the
two Team Meetings.

| Deliverable | Type | Semester · due | Acceptance criterion | Owner · status *(Oct)* | **At submission, 7 Dec 2026** |
|---|---|---|---|---|---|
| Project Abstract and presentation | Report | 298A · 10 Sep 2026 | Topic and baseline approved | Jenil · complete | **Delivered** |
| Workbook 1 (Sections 1–2) | Report | 298A · 7 Oct 2026 | Rubric 1.1–2.5 and References | Jenil · complete | **Delivered** |
| Data pipeline: ingestion, cleaning, disjoint splits, EDA | Development application | 298A · 8 Oct 2026 | DR-1, DR-2, DR-4; one command; leakage gate passes | Yash · complete (PR #18, #21) | **Delivered.** Manifest re-derives byte-identically; nightly CI green |
| Progress Report 2 | Report | 298A · 22 Oct 2026 | Minutes and status corroborated by Linear and the repository | Jenil · planned | **Delivered** |
| Evaluation harness and baseline reproduction | Development application | 298A · 12 Nov 2026 | FR-5, AI-2, AI-3 | Shibin · in progress | **Split.** Harness delivered (§6.1). **Baseline not reproduced** — §4.6 reports it as a documented non-reproduction; 298-52 open |
| Models 1 and 2 (zero-shot, QLoRA), three seeds | Prototype | 298A · 12 Nov 2026 | AI-1 with AI-2 statistics; AI-7 GPU-hours logged | Sarvesh · in progress | **Delivered.** A100, seeds 13/42/1337 (§4.5) |
| Cloud-deployed served system with web interface | Prototype | 298A · 12 Nov 2026 | FR-1 to FR-4, FR-7 on the two 298A variants | Prakhar · planned | **Not delivered as specified.** The prototype is **local only** — `make demo` on `127.0.0.1:8000` (§5.2). The interface exists; the deployment does not |
| Workbook 2 (Sections 3–4) | Report | 298A · 11 Nov 2026 | Workbook 2 rubric | Jenil · planned | **Delivered** |
| 800-item evaluation set, guidelines and datasheet | Dataset (released) | 298A · 7 Dec 2026 | DR-3, DR-5, DR-7 | Jenil · in progress (0/800) | **Not delivered — still 0 of 800.** Schema, guidelines and validator exist; items do not. Moved to 298B (§8.2) |
| Failure taxonomy (50+ cases) and benchmark table | Report | 298A · 7 Dec 2026 | AI-6, AI-8; three seeds with statistics | Shibin · planned | **Delivered.** 100 outputs coded blind (§6.4); benchmark table in §6.2. Inter-coder agreement **not** measured |
| Final Project Report, slides and Conference Day | Report | 298A · 7–8 Dec 2026 | Final report rubric; FR-6 reproducibility check | Jenil · planned | **In progress on the due date** |
| Models 3 and 4, control arms, ablations | Development application | 298B · Spring 2027 | AI-1, AI-4, AI-7, AI-8, DR-6 | Sarvesh · planned | **298B.** M2 ablation (seven arms) delivered early in 298A (§6.3); M3/M4 and controls carried forward (§8.3) |
| Blinded native-speaker evaluation | Report | 298B · Spring 2027 | AI-5 | Jenil · planned | **298B.** Blocked on the gold set |
| Complete application with retraining pipeline, evaluation gate and rollback | Production application | 298B · Spring 2027 | FR-1 to FR-7 on all five variants | Prakhar · planned | **298B.** The retraining design — trigger, versioning, gate, rollback — is written in §8.5 |

*Table 1.3.1 Deliverables by type, semester, acceptance criterion and owner.*

In 298A the team planned to deliver the documented dataset, tokenizer and code-mixing analysis,
a one-command evaluation harness, a baseline reproduction, Models 1 and 2, and a cloud-deployed
prototype. Model 2 is in 298A because the course requires the first model to be trained or
adapted, which a prompted backbone is not.

In 298B the team delivers Models 3 and 4, both control arms, the ablation suite, blinded
native-speaker evaluation, a failure taxonomy, and the complete application with a retraining
pipeline, evaluation gate and rollback.

All software is released in one public repository with a pinned environment, recorded seeds,
logged configurations and reproduction instructions. The evaluation set, guidelines and datasheet
are released for reuse — **the guidelines and datasheet exist; the set does not yet.**

**Three of the eleven 298A deliverables did not land as written**, and each is reported in the
section that owns it rather than here: the baseline (§4.6), the cloud deployment (§5.2) and the
800-item evaluation set (§8.2). The remaining eight were delivered.
