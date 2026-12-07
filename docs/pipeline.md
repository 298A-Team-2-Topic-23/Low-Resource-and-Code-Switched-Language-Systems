# The data pipeline, source to warehouse

Written by Thomas Lnu, Shibin Biji.

`scripts/pipeline.py` runs the project's whole data pipeline as one command. The stages were
already in the repository as separate, tested scripts. This runs them in order, stops at the
first failure, and writes one report of what happened.

```bash
python scripts/pipeline.py              # or: make pipeline
```

It takes about 8 seconds on the real corpus, and it needs no GPU and no manual download.

```mermaid
flowchart LR
  A[extract<br/>HinGE, pinned + hashed] --> B[validate<br/>misalignment gate]
  B --> C[transform<br/>ingest · clean · split · stats]
  C --> D{{leakage gate}}
  D --> E[verify<br/>splits = committed manifest]
  E --> F[prepare<br/>SFT + multi-ref eval files]
  F --> G[(load<br/>SQLite warehouse)]
  G --> H[query]
  G --> I[monitor<br/>drift vs last run]
```

## The eight stages

| # | Stage | What it does | Script | Stops the pipeline when |
|---|---|---|---|---|
| 1 | extract | Downloads HinGE from the authors' Hugging Face page at a pinned revision and checks its SHA-256 | `fetch_data.py` | The file's hash differs from the pinned one |
| 2 | validate | Checks the raw rows for misaligned or mislabelled text before anything is built on them | `validate_raw.py` | More than 5% of rows look misaligned |
| 3 | transform | Ingests (one record per human reference), cleans with six filters, splits 80/10/10 by source, computes the statistics | `run_pipeline.py` | The **leakage gate** finds a test sentence in train |
| 4 | verify | Checks that the splits are byte-identical to the committed manifest | in `pipeline.py` | Any split hash differs |
| 5 | prepare | Builds the training file and the multi-reference test file the models use | `build_sft_data.py` | Counts or ids disagree with the manifest |
| 6 | load | Loads every stage, raw to prepared, into a SQLite warehouse | `load_warehouse.py` | The load fails |
| 7 | query | Runs the warehouse's demonstration SQL queries | `warehouse_demo.py` | A query fails |
| 8 | monitor | Compares this run with the last committed one and flags drift | `monitor_pipeline.py` | Counts drift beyond 1%, or a gate fails |

Each stage runs as its own process, with its output in its own log file. When a stage fails,
every stage after it is marked **skipped**, so nothing runs on bad input.

## What a run produces

Everything goes to `out/pipeline/<run id>/`, which is gitignored, so a run never overwrites the
committed `reports/` or manifests:

| File | What it is |
|---|---|
| `report.md`, `report.json` | Every stage with its status, time, log and output hashes, plus the key numbers |
| `logs/NN_<stage>.log` | Each stage's full output |
| `reports/` | Statistics, raw validation, figures |
| `manifests/` | The split manifest this run produced |
| `sft/` | Training and evaluation files |
| `warehouse.sqlite` | The warehouse |
| `pipeline_monitor.json` | The drift report |

`python scripts/pipeline.py --publish` also copies a passing real-corpus report to
`reports/pipeline_run.md`, which is committed.

## Other ways to run it

| Command | Use |
|---|---|
| `python scripts/pipeline.py --input data/raw/hinge.csv` | A local copy of the corpus, for example one converted from `HinGE.pkl` |
| `python scripts/pipeline.py --synthetic` or `make pipeline-offline` | No network: a generated corpus through the same chain. Its numbers are not results |
| `python scripts/pipeline.py --inject-leak 3` or `make pipeline-leak-demo` | **Demonstration only.** Copies 3 test sentences into train, so the leakage gate stops the pipeline |
| `python scripts/pipeline.py --list` | Lists the stages |

The same chain also runs on a schedule. `.github/workflows/pipeline.yml` runs every night at
06:17 UTC on a bare Python 3.9.

## Showing it — about 3 minutes

1. **Run it live.** Open a terminal in the repository and run `make pipeline`.

   > "This is our whole data pipeline in one command. It downloads HinGE from the authors at a
   > pinned version and checks its hash, validates it, cleans it with six filters, splits it
   > with a leakage gate, proves the splits match the ones we committed, builds the model
   > files, loads everything into a warehouse, and checks for drift. Eight stages in about
   > eight seconds."

2. **Open the report**, the path it prints at the end.

   > "Every stage, its time and its log. 4,799 records in, 125 removed — and the six filters
   > add up to exactly 125, because each removal is charged to the first filter that catches
   > it — 4,674 kept, split 3,738 / 468 / 468. The verify stage shows the splits are
   > byte-for-byte the ones we committed in October, so every model is trained and tested on
   > the same data."

3. **Show a gate working.** Run `make pipeline-leak-demo`.

   > "Here I plant three test sentences in the training data. The leakage gate catches them,
   > the pipeline stops at transform, and every later stage is skipped. Nothing is loaded
   > into the warehouse, and the real split files are untouched."

4. **If there is time:** show the nightly runs on the repository's Actions tab, or open
   `warehouse.sqlite` and query it.

## Measured on the real corpus

From `reports/pipeline_run.md`: all 8 stages passed in under 8 seconds.

- 4,799 records ingested from 1,976 source rows, 125 removed, 4,674 kept.
- Splits of 3,738 / 468 / 468, matching the committed manifest byte for byte.
- A leakage gate with 0 exact and 0 near-duplicate overlaps.
- A warehouse holding 4,799 raw records and 4,674 records at each later stage.
- No drift against the last committed run.

Tests: `tests/test_pipeline_orchestrator.py`.
