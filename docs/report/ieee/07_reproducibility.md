Any result that cannot be regenerated is treated here as not obtained. The
repository was audited from a **fresh clone three times** — 11/09, 12/05 and
12/07 — and the checklist below reports the state at the final commit.

!TABLE Reproducibility Checklist Against Final Main
| Requirement | Status | Evidence |
|---|---|---|
| Pinned environment and lockfile | **Met for the demo path** | `requirements-demo.txt` installs on macOS arm64 and Linux; the full stack is Linux + CUDA only |
| Seeds recorded for every reported run | **Met** | `runs/*.json`; M1/M2 seeds 13, 42, 1337 |
| Experiment tracking per run | **Met** | `common/run_contract.py`: config, metrics, artifacts |
| Dataset versioning | **Met** | Split manifest regenerates **byte-identically**; nightly CI re-verifies |
| Documented hardware and runtime | **Met** | A100-SXM4-40GB (M1/M2), L4 (ablation), Apple M4 (pipeline, demo) |
| README an outsider can follow | **Met** | Verified from a clean clone twice |
| Automated tests | **Met** | **437 passed, 5 skipped**; **364 passed, 13 skipped** from a clean clone on the demo stack |

**The 12/07 re-run, on the final commit.** A clone into an empty directory, a new virtual
environment, and the pipeline run on the real corpus: install **exit 0**, tests **364 passed /
13 skipped**, pipeline **exit 0 in 9.0 s**, and the split manifest regenerated
**byte-identically** at 3,738/468/468 on a machine that had never run it. The fewer passes are
the dependency set, not the code — the demo stack skips tests that need the full training stack,
and the 12/05 audit recorded the same effect.

One note on that run, because it is the kind of thing an audit exists to catch: the pipeline step
was first invoked with a flag that does not exist, the script exited with a usage error, and the
subsequent `git status` reported a clean tree **because nothing had run**. A clean status after a
command that did not execute is not evidence of anything. The step was re-run correctly and the
figures above are from that run.

**The honest gap.** The course asks that another team clone the repository and
run it without help, then report what happened. **No external team did this.**
That report does not exist, and we cite our own clean-clone audits instead. A
documented absence is worth more than a vague claim of external validation.

**What the audits found and what remains open.** The critical check holds: the
frozen manifest regenerates byte-identically and the leakage gate passes. Two
findings were fixed during the period — the demo no longer overwrites committed
evidence under `reports/`, and §III-F's statistics now trace to their artifacts
at 50 of 50 claims. Four remain open: the full training stack cannot install on
Apple Silicon; figures differ pixel-wise across machines because of font
fallback, though their data is identical; a `make presubmit` target is referenced
but does not exist; and one documented analysis input is absent.

**Two defects in our own record-keeping**, reported here rather than left for a
reader to find. The compute roll-up double-counts roughly 27 finished GPU-hours
through a broken arm attribution, as §IV-E states. And the Linear board has
repeatedly carried issues marked Done with no artifact on `main` — audited on
12/07, five of eight recently-closed issues had none, including a cloud
deployment that does not exist and an 800-item evaluation set that holds zero
items. Both are now corrected on the board; the durable fix is mechanical and is
specified in §VIII.
