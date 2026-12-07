# Reproducibility re-run on final main, 7 December 2026

Linear **298-95**. Performed by Waghmare, Sarvesh, against `main` at **`f3ecf14`** — the final
commit before the submission pull request. This is the re-run the 9 November audit asked for
(*"Run this again in the last week before 5 December… A re-run on the final `main` is what the
hand-off can cite"*) and the third pass overall, after
[`reproducibility_2026-11-09.md`](reproducibility_2026-11-09.md) and
[`reproducibility_2026-12-05.md`](reproducibility_2026-12-05.md).

**Scope is narrower than the two full audits, and deliberately so.** Those walked 35 documented
steps. This pass re-runs the subset that can invalidate a reported result — clone, install, tests,
and the frozen-split regeneration — on the final commit. It does not re-check the figure, notebook
and documentation findings; those stand as the 5 December audit recorded them.

## Method

- `git clone` of the GitHub repository into an empty directory. No working-tree state carried over.
- New virtual environment on stock Python 3.9 (`python3 -m venv`), `requirements-demo.txt`.
- The HinGE corpus was copied in rather than fetched, as in the previous passes; its absence is
  already covered by step 08 of the 5 December audit.
- macOS 26 (Darwin 25.5.0), Apple Silicon.

## Result

| Step | Command | Result |
|---|---|---|
| 1 Clone | `git clone … repo` | **exit 0**, 9.3 s, at `f3ecf14` |
| 2 Install | `.venv/bin/pip install -r requirements-demo.txt` | **exit 0** |
| 3 Tests | `.venv/bin/python -m pytest -q` | **364 passed, 13 skipped**, 43.2 s |
| 4 Pipeline | `run_pipeline.py --input data/raw/hinge.csv` | **exit 0**, **9.0 s** (ingest 0.2, clean 0.4, split 7.1, eda 1.2) |
| 5 Manifest | `git status` on `data/processed/manifests/` | **clean — byte-identical** |
| 6 Splits | read back from the manifest | **3,738 / 468 / 468** |

**The critical check still holds.** Regenerating the split manifest from the raw corpus with seed
42 produces a byte-identical file on a machine that had never run the pipeline before, and the
leakage gate passed. That is the property every result in sections 4, 6 and 8 depends on, and it
has now held across three audits and thirty-plus commits.

## Two numbers that differ from the working tree, and why

**364 passed / 13 skipped here, against 437 passed / 5 skipped on the development machine.** The
difference is the dependency set, not the code: `requirements-demo.txt` is the laptop stack, and
tests needing the full training stack or the report builders skip rather than fail. The 5 December
audit recorded the same effect at 346/10 against a then-current 370. **A clean clone on the demo
stack is expected to report fewer passes and no failures**, and that is what happened.

## Limits of this pass, stated

- **Run against `f3ecf14`, not against the submission commit.** The pull request that follows adds
  `docs/report/ieee/`, a second report builder and its tests. It touches no pipeline, model or
  evaluation code, so the manifest result above is unaffected — but this audit was not run against
  the final merge, and that is a real gap rather than a technicality.
- **One command in the first attempt was wrong.** Step 4 was first run as
  `run_pipeline.py --source hinge`, which is not a valid flag; the script exited with a usage
  error, and step 5 then reported a clean tree because *nothing had run*. A clean `git status`
  after a command that did not execute is not evidence of reproducibility. The step was re-run
  correctly with `--input`, and the result above is from that run. The failure mode is recorded
  because it is exactly the kind of vacuous pass an audit exists to catch.
- **No external team** cloned and ran this repository. Section 7 states that absence plainly; it
  is unchanged by this pass.
- Figure pixel-drift, the macOS full-stack install failure, the missing `make presubmit` target and
  the absent `data/hinge_tagged.conll` remain open from 5 December and were not re-checked.
