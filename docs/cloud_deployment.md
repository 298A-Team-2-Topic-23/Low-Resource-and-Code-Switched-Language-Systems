# Cloud deployment: the automated ETL pipeline on Google Cloud

Written by Thomas Lnu, Shibin Biji.

Workbook 2 feedback: *"Cloud Deployment (Automated ETL Pipeline — work on this for final demo)."*
This is that deployment. The project's data pipeline runs **by itself, every night, on Google
Cloud**, with nobody starting it:
- it extracts HinGE from its source and transforms it;
- it loads the result into a cloud data warehouse;
- it records every run, so its health can be monitored and shown on a dashboard.

```mermaid
flowchart LR
  S[Cloud Scheduler<br/>every day 06:17 UTC] -->|starts| J[Cloud Run job<br/>lrcs-etl<br/>container]
  HF[(Hugging Face<br/>HinGE, pinned)] -->|extract| J
  J -->|"8 stages:<br/>extract · validate · transform<br/>verify · prepare · load · query · monitor"| J
  J -->|every run's files| G[(Cloud Storage<br/>gs://PROJECT-lrcs-etl)]
  J -->|warehouse tables<br/>+ run history| B[(BigQuery<br/>dataset lrcs)]
  B --> L[Looker Studio<br/>dashboard]
  J -->|logs| CL[Cloud Logging]
```

## What runs where

| Component | Google Cloud service | What it does |
|---|---|---|
| Schedule | **Cloud Scheduler** `lrcs-etl-nightly` | Starts the job every day at 06:17 UTC |
| Compute | **Cloud Run job** `lrcs-etl` | Runs `cloud/etl_job.py` in a container (`Dockerfile`): the whole pipeline (`scripts/pipeline.py`), then publishes |
| Data lake | **Cloud Storage** `gs://PROJECT-lrcs-etl` | `runs/<run id>/` per run: the raw corpus, report, statistics, figures, manifests, evaluation files, SQLite warehouse and logs. `latest/` mirrors the newest passing run |
| Warehouse | **BigQuery** dataset `lrcs` | The stage tables (raw, preprocessed, transformed, prepared records; attrition; code-mixing; references per source), replaced by each passing run. `etl_runs` and `etl_stage_runs` are **appended** every run: the monitoring history |
| Dashboard | **Looker Studio** over BigQuery views | `v_run_history`, `v_daily_health`, `v_stage_performance`, `v_rows_per_stage`, `v_attrition`, `v_split_sizes` (`deploy/gcp/views.sql`) |
| Monitoring | **Cloud Run executions + Cloud Logging** | Every run's logs. A failed run exits non-zero, so Cloud Run marks the execution **failed** |
| Identity | **Service account** `lrcs-etl` | The job's identity, with only object access to its bucket and BigQuery data and job roles |

**When a run fails**, for example if the leakage gate trips or HinGE's hash changes:
- the stages after the failure are skipped;
- the run is still recorded in `etl_runs`, with the stage it stopped at, and its logs are uploaded;
- the BigQuery stage tables keep the **last good run's** data, so the warehouse is never half-replaced;
- the execution shows as failed in the console.

## Deploying it: one time, about 15 minutes

You need a Google account and a Google Cloud project with billing turned on. New accounts get
free trial credit, and this deployment's expected cost is about **$0 a month** (see Cost below).

1. **Create a project.** Go to https://console.cloud.google.com → project picker → **New
   project**, and name it, for example `lrcs-etl-demo`. Write down its **Project ID**.
2. **Turn on billing** for it: **Billing → Link a billing account**. The free trial or course
   credits are fine.
3. **Open Cloud Shell**, the `>_` button at the top right of the console. It's a terminal
   that's already signed in to your account.
4. **Paste these lines**, replacing `YOUR_PROJECT_ID`:

   ```bash
   git clone https://github.com/298A-Team-2-Topic-23/Low-Resource-and-Code-Switched-Language-Systems.git
   cd Low-Resource-and-Code-Switched-Language-Systems
   bash deploy/gcp/deploy.sh YOUR_PROJECT_ID
   ```

   If Cloud Shell asks to **Authorize**, click **Authorize**. The script prints 8 steps. The
   first deploy takes about 5–8 minutes, most of it building the container. It ends by running
   the job once and printing the run history, then the console links.

Running it again is safe: it updates what exists and creates what doesn't. To remove
everything: `bash deploy/gcp/teardown.sh YOUR_PROJECT_ID`.

## The dashboard: Looker Studio, about 5 minutes

1. Open https://lookerstudio.google.com → **Blank report** → **BigQuery** → your project →
   dataset `lrcs`.
2. Add `v_run_history` and make a **table**: run, started, passed, failed stage, seconds,
   records kept.
3. **Add data** → `v_daily_health`: a **time series** of `passed_runs` and `failed_runs` by
   `run_date`.
4. **Add data** → `v_rows_per_stage`: a **bar chart** of `records` by `stage`, the funnel
   4,799 → 4,674.
5. **Add data** → `v_stage_performance`: a **bar chart** of `avg_seconds` by `stage`.
6. Optional: `v_attrition` as a table, and `v_split_sizes` as a pie chart.

Share the report (**Share → anyone with the link can view**) and put the link in the final
deck.

## Showing it in the final demo, about 3 minutes

1. **Cloud Scheduler** page: *"This starts our pipeline every night at 06:17 UTC; nobody
   presses a button."* Click **Force run** to start it live.
2. **Cloud Run → Jobs → lrcs-etl → Executions**: *"Each row is a night's run: green passed,
   red failed. This one just started."* Open it and show the logs:
   `[1/8] extract … [8/8] monitor … PIPELINE PASSED`, then
   `storage 22 files`, `bigquery 8 tables replaced`.
3. **Cloud Storage → the bucket → `runs/`**: *"Every run keeps its raw data, report, figures,
   manifests and warehouse, so any run can be audited later."* Open `latest/report.md`.
4. **BigQuery → `lrcs`**: run
   `SELECT * FROM lrcs.v_run_history` and `SELECT * FROM lrcs.v_rows_per_stage`. *"The
   warehouse is queryable with SQL: 4,799 raw records to 4,674 prepared, and the run history
   is the monitoring record."*
5. **Looker Studio**: *"The same tables as a live dashboard: runs per day, passes and
   failures, how long each stage takes."*
6. *"If a check fails, for example the corpus hash changes or a test sentence leaks into
   training, the run stops, is marked failed here, and the warehouse keeps the last good
   data."*

## Cost

A run takes about 15–30 seconds of one vCPU and moves a few megabytes, once a day.

| Service | This deployment, per month | Free tier |
|---|---|---|
| Cloud Run jobs | about 30 runs × under 1 vCPU-minute | 180,000 vCPU-seconds |
| Cloud Scheduler | 1 job | 3 jobs per billing account |
| Cloud Storage | a few MB a day in us-west1 | 5 GB in us-west1 |
| BigQuery | under 50 MB stored, tiny queries | 10 GB storage, 1 TB queries |
| Cloud Build, Artifact Registry | one build per deploy, one ~200 MB image | free build minutes; 0.5 GB storage |

Expected cost: **$0**, within the free tiers. Run `teardown.sh` after the course to be sure.

## Checked before deploying

None of this needs a Google Cloud account to check:

| Check | How |
|---|---|
| The job runs the whole pipeline and publishes the right files and tables | `python cloud/etl_job.py --sink local:out/cloud_sink`. The local sink writes the bucket objects and BigQuery tables as files. Real HinGE: 8/8 stages, 22 files, 4,799 raw records |
| The container works | `Dockerfile` built and run with the local sink: the pipeline passed inside the image, fetching HinGE itself. This test caught a crash (no `git` in the image), which is fixed |
| The dashboard SQL is right | `deploy/gcp/views.sql` parsed as BigQuery SQL, then run against the job's real output in DuckDB: every view returns the expected numbers |
| The deploy script's commands are right | Every `gcloud`/`bq` subcommand and flag checked against Google Cloud SDK 570; `shellcheck` clean |
| Tests | `tests/test_cloud_etl.py`: a passing run publishes everything; a failed run is recorded but keeps the last good tables; type mapping; the Google Cloud client calls; config consistency |

Not checkable without a project: the deployment itself. The first run of `deploy.sh` is that
check, and it ends by running the job and printing the result.

## Files

| File | What it is |
|---|---|
| `cloud/etl_job.py` | The job: runs the pipeline, publishes to Cloud Storage and BigQuery |
| `cloud/requirements.txt` | Its libraries (Cloud Storage, BigQuery, matplotlib), pinned |
| `Dockerfile`, `.dockerignore`, `.gcloudignore` | The container Cloud Run runs |
| `deploy/gcp/deploy.sh` | Creates and deploys everything, then runs it once |
| `deploy/gcp/views.sql` | The dashboard views |
| `deploy/gcp/teardown.sh` | Removes everything |
| `tests/test_cloud_etl.py` | Tests |

The GitHub Actions workflow (`.github/workflows/pipeline.yml`) still runs every night as a CI
gate on the code. The Cloud Run job is the deployed ETL that keeps the warehouse up to date.
