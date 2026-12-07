Linear **298-94**. Written by Savalia, Jenil Sanjaybhai.

I built the project's evaluation rules and assembled two of its submitted documents. The work
I would point to first is filed under **298-74**, whose title does not describe it: I replaced
the project's primary metric. Waghmare wrote the tokenizer-study and ablation notebooks. I ran
them, and on 1 December the study showed the English source, submitted untouched, scoring 62.15
raw chrF++, above every system and above a human translator. I wrote and registered chrF++_hi in
response: the masking rule in `evaluation/run_eval.py` with the tests that pin it, and a
validity rule committed before any system was scored on the new metric
(`reports/metric_registration_2026-12-01.md`, `e01fbee`, `9b01cb9`, PR
[#71](https://github.com/298A-Team-2-Topic-23/Low-Resource-and-Code-Switched-Language-Systems/pull/71)).
I pre-registered H2′ before the run that judged it (`fd2d97e`, also PR #71) and banked that run
(`6bcc83c`, PR
[#74](https://github.com/298A-Team-2-Topic-23/Low-Resource-and-Code-Switched-Language-Systems/pull/74)).
I hardened the M2 ablation notebook so that a dropped Colab runtime resumes and the generations
are kept (`87b7dd0`, PR
[#70](https://github.com/298A-Team-2-Topic-23/Low-Resource-and-Code-Switched-Language-Systems/pull/70)),
ran its seven arms on an L4 on 2 December, and banked the
result with its 15 hypothesis files and the two defects my audit of the run found (`f2cf3aa`,
`31b74fe`, PR
[#77](https://github.com/298A-Team-2-Topic-23/Low-Resource-and-Code-Switched-Language-Systems/pull/77)).
Those kept files are why sections 4.5 and 6.5 can quote M2 on the current metric at all, since
the 11 November generations were lost. Under **298-84** I pre-registered the error-analysis
codebook and wrote its blind coding tool on 9 November, before any real output existed
(`a5162cb`, PR
[#53](https://github.com/298A-Team-2-Topic-23/Low-Resource-and-Code-Switched-Language-Systems/pull/53)),
and section 6.4 of this report is the failure study run under it, with the change of systems
recorded as a dated amendment before any sheet was generated (`7bdfb4b`). Under **298-66** I
wrote Workbook 2 section 4.1, Model Proposals, and `analysis/variant_cost_hinge.py`, which
measures what spelling variants cost the tokenizer on HinGE (`a8839dd`, PR
[#38](https://github.com/298A-Team-2-Topic-23/Low-Resource-and-Code-Switched-Language-Systems/pull/38)).
Under **298-71** I wrote `scripts/build_workbook2.py` and the back matter, and assembled and
submitted T2.A6 (`354c449`, `7a0925a`, PRs
[#39](https://github.com/298A-Team-2-Topic-23/Low-Resource-and-Code-Switched-Language-Systems/pull/39),
[#52](https://github.com/298A-Team-2-Topic-23/Low-Resource-and-Code-Switched-Language-Systems/pull/52)).
Earlier, under **298-12** I wrote annotation guidelines v1 and ran the 50-item pilot with its
agreement script (`6d832b1`, PR
[#6](https://github.com/298A-Team-2-Topic-23/Low-Resource-and-Code-Switched-Language-Systems/pull/6)),
and under **298-32** I wrote Workbook 1 section 1.1 (`f63f656`, PR
[#12](https://github.com/298A-Team-2-Topic-23/Low-Resource-and-Code-Switched-Language-Systems/pull/12)).
One thing I did not finish: the 800-item gold set (298-21, 298-55) stands at zero items, and the
agreement study that depends on it (298-80) has a registered protocol and no data
(`7a068df`, PR
[#54](https://github.com/298A-Team-2-Topic-23/Low-Resource-and-Code-Switched-Language-Systems/pull/54)).
Both move to 298B.

| | |
|---|---|
| Linear issues closed | 298-12, 298-32, 298-66, 298-71 |
| Linear issues worked, still open | 298-74, 298-84; 298-21, 298-55 and 298-80 moved to 298B |
| Labels worked | eval, writing, data |
| Key PRs | [#6](https://github.com/298A-Team-2-Topic-23/Low-Resource-and-Code-Switched-Language-Systems/pull/6), [#12](https://github.com/298A-Team-2-Topic-23/Low-Resource-and-Code-Switched-Language-Systems/pull/12), [#38](https://github.com/298A-Team-2-Topic-23/Low-Resource-and-Code-Switched-Language-Systems/pull/38), [#39](https://github.com/298A-Team-2-Topic-23/Low-Resource-and-Code-Switched-Language-Systems/pull/39), [#52](https://github.com/298A-Team-2-Topic-23/Low-Resource-and-Code-Switched-Language-Systems/pull/52), [#53](https://github.com/298A-Team-2-Topic-23/Low-Resource-and-Code-Switched-Language-Systems/pull/53), [#54](https://github.com/298A-Team-2-Topic-23/Low-Resource-and-Code-Switched-Language-Systems/pull/54), [#70](https://github.com/298A-Team-2-Topic-23/Low-Resource-and-Code-Switched-Language-Systems/pull/70), [#71](https://github.com/298A-Team-2-Topic-23/Low-Resource-and-Code-Switched-Language-Systems/pull/71), [#74](https://github.com/298A-Team-2-Topic-23/Low-Resource-and-Code-Switched-Language-Systems/pull/74), [#77](https://github.com/298A-Team-2-Topic-23/Low-Resource-and-Code-Switched-Language-Systems/pull/77) |
| GPU-hours I spent | 13.339 of the project's 15.441: 12.402 on the ablation (11.613 training, 0.789 generation), and 0.576 and 0.361 on the two tokenizer-study runs of 1 December |
