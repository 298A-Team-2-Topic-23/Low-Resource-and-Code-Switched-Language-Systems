# Cloud deployment: the automated ETL pipeline

Written by Thomas Lnu, Shibin Biji.

Workbook 2 feedback: *"Cloud Deployment (Automated ETL Pipeline — work on this for final demo)."*
This is that deployment. The project's data pipeline runs **by itself, every night, in the
cloud**, with nobody starting it:
- it extracts HinGE from its source and transforms it;
- it loads the result into a cloud data warehouse;
- it records every run, so its health can be monitored.

The deployed version is **AWS**: it has been running since 8 December 2026 (see *Deployed*,
below). A Google Cloud version of the same job is also in the repository (see the end of this
page). Both run the same code, `cloud/etl_job.py`.

```mermaid
flowchart LR
  E[EventBridge rule<br/>every day 06:17 UTC] -->|invokes| L[Lambda function<br/>lrcs-etl]
  HF[(Hugging Face<br/>HinGE, pinned)] -->|extract| L
  L -->|"8 stages:<br/>extract · validate · transform<br/>verify · prepare · load · query · monitor"| L
  L -->|every run's files<br/>+ warehouse data| S[(S3 bucket<br/>lrcs-etl-ACCOUNT-REGION)]
  S --> A[Athena<br/>database lrcs:<br/>tables + views]
  L -->|logs, errors| C[CloudWatch]
```

## What runs where

| Component | AWS service | What it does |
|---|---|---|
| Schedule | **EventBridge rule** `lrcs-etl-nightly` | Invokes the function every day at 06:17 UTC |
| Compute | **Lambda function** `lrcs-etl` (Python 3.12, 2 GB) | Runs `cloud/aws_lambda.py`: the whole pipeline (`scripts/pipeline.py`), then publishes |
| Data lake | **S3** `lrcs-etl-ACCOUNT-REGION` (private) | `runs/<run id>/` per run: the raw corpus, report, statistics, manifests, evaluation files, SQLite warehouse and logs. `latest/` mirrors the newest passing run |
| Warehouse | **S3 + Athena**, database `lrcs` | `warehouse/<table>/` holds each table as JSON lines; Athena tables read them with SQL. The stage tables (raw, preprocessed, transformed, prepared records; attrition; code-mixing; references per source) are replaced by each passing run. `etl_runs` and `etl_stage_runs` are **appended** every run: the monitoring history |
| Dashboard | **Athena views** | `v_run_history`, `v_daily_health`, `v_stage_performance`, `v_rows_per_stage`, `v_attrition`, `v_split_sizes` (`deploy/aws/views.sql`) |
| Monitoring | **CloudWatch** | Every run's log. A failed run raises an error, so the invocation counts as an **error** in the Lambda console's Monitor tab |
| Identity | **IAM role** `lrcs-etl-lambda` | The function's identity: it can write logs and read and write **only its own bucket** |

**When a run fails**, for example if the leakage gate trips or HinGE's hash changes:
- the stages after the failure are skipped;
- the run is still recorded in `etl_runs`, with the stage it stopped at, and its logs are uploaded;
- the warehouse tables keep the **last good run's** data;
- the invocation shows as an error.

## Deployed: AWS, us-east-1, 8 December 2026

`deploy/aws/deploy.sh` was run from AWS CloudShell in **US East (N. Virginia), us-east-1**, at
commit `86e1950`. Every resource was created by the script:

| Resource | Name |
|---|---|
| S3 bucket | `lrcs-etl-ACCOUNT-us-east-1` (private) |
| IAM role | `lrcs-etl-lambda` |
| Lambda function | `lrcs-etl` (Python 3.12, 2 GB, 15 min timeout) |
| EventBridge rule | `lrcs-etl-nightly`, `cron(17 6 * * ? *)`: every day at 06:17 UTC |
| Athena | database `lrcs`: 10 tables and 6 views |

**The first runs in the cloud**, as `v_run_history` in Athena returned them:

| Run | Passed | Failed stage | Seconds | Records kept | Train | Dev | Test |
|---|---|---|---|---|---|---|---|
| `20261208T083857Z_hf` | true | — | 14.61 | 4,674 | 3,738 | 468 | 468 |
| `20261208T083546Z_hf` | true | — | 13.91 | 4,674 | 3,738 | 468 | 468 |

Both runs fetched HinGE inside Lambda and passed every stage. Each one:
- published 18 files to S3;
- replaced the 8 warehouse tables, with `raw_records` holding 4,799 rows;
- appended its row to `etl_runs` and 8 rows to `etl_stage_runs`.

The counts and splits are the same as the local pipeline and the committed manifest.

**What the first deployment found, and how each was fixed:**

| Problem | Fix |
|---|---|
| Athena rejected the `v_run_history` view: *"Unsupported Hive type: timestamp(3) with time zone"*. The Glue catalog has no time-zone timestamp | The run times are UTC, so the view casts them to `timestamp` (`6034641`) |
| The closing run-history printout failed: *"Row should have 8 elements, instead it has 7"*. The CLI's table output rejects a null cell, and a passing run has no `failed_stage` | The query returns every cell as text, with `-` for empty (`86e1950`) |
| A first, partial deploy landed in us-west-2, because CloudShell follows the console's region | The us-east-1 deployment is the one kept. The us-west-2 copy is removed with `AWS_REGION=us-west-2 bash deploy/aws/teardown.sh`, which keeps the shared IAM role while the function exists in another region |

The pipeline itself needed no change: it ran in Lambda on the first attempt.

## Deploying it: one time, about 10 minutes

You need an AWS account (the free plan is fine). You create nothing by hand: the script
creates the bucket, the role, the function, the schedule and the Athena tables.

1. **Pick the region.** In the console's top bar, choose the region to deploy to. The project's
   deployment is in **US East (N. Virginia), us-east-1**. Any region works, and the deployment
   goes wherever this is set, so open the demo pages in the same region.
2. **Open CloudShell**, the `>_` icon in the top bar. It's a terminal that's already signed
   in as you.
3. **Paste these lines:**

   ```bash
   git clone --branch shibin/gcp-cloud-etl https://github.com/298A-Team-2-Topic-23/Low-Resource-and-Code-Switched-Language-Systems.git
   cd Low-Resource-and-Code-Switched-Language-Systems
   bash deploy/aws/deploy.sh
   ```

   It prints 7 steps. Step 6 runs the pipeline once in Lambda, which takes about a minute.
   Step 7 sets up Athena and prints the run history as a table, ending with **"Deployed."**
   and the console links. Once this branch merges, leave out `--branch shibin/gcp-cloud-etl`.

Running it again is safe: it updates what exists. To remove everything:
`bash deploy/aws/teardown.sh`, which asks before deleting anything.

**Recommended:** go to **Billing and Cost Management → Budgets → Create budget → Zero spend
budget**. AWS then emails you if anything ever costs money.

## Showing it in the final demo, about 3 minutes

1. **EventBridge → Rules → `lrcs-etl-nightly`**: *"This runs our pipeline every night at 06:17
   UTC; nobody presses a button."*
2. **Lambda → `lrcs-etl` → Test → Test** (any test event): *"I'll start tonight's run now."*
   The result shows the log:
   - `[1/8] extract … [8/8] monitor`, `PIPELINE PASSED`;
   - `storage 18 files`;
   - `warehouse 8 tables replaced: raw_records (4,799) …`.
   
   Then open **Monitor**: *"Every run: invocations, duration, and errors if one failed."*
3. **S3 → the `lrcs-etl-…` bucket → `runs/`**: *"Every run keeps its raw data, report,
   manifests and warehouse, so any run can be audited."* Open `latest/report.md`.
4. **Athena → Query editor**, database `lrcs`:

   ```sql
   SELECT * FROM v_run_history;
   SELECT * FROM v_rows_per_stage;
   SELECT * FROM v_attrition;
   SELECT * FROM v_stage_performance;
   ```

   *"The warehouse is queryable with SQL: 4,799 raw records to 4,674 prepared, the six
   cleaning filters, and the run history is the monitoring record: when each run happened,
   whether it passed, and how long each stage took."*
5. *"If a check fails, for example the corpus hash changes or a test sentence leaks into
   training, the run stops, is recorded as failed, the warehouse keeps the last good data,
   and the error shows here."*

## Cost

A run takes about 15–60 seconds and moves a few megabytes, once a day.

| Service | This deployment, per month | Free tier |
|---|---|---|
| Lambda | about 30 runs × ~1 minute × 2 GB, about 3,600 GB-seconds | 400,000 GB-seconds and 1M requests, always free |
| EventBridge | 1 scheduled rule | Scheduled rules are free |
| S3 | a few MB a day | Covered by the free plan's credits |
| Athena | a few demo queries, each scanning under 10 MB | $5 per TB scanned: under $0.01 |
| CloudWatch Logs | a few KB a day | 5 GB free |

Expected cost: **about $0**. Run `teardown.sh` after the course to be sure.

## Checked before deploying

None of this needs an AWS account to check:

| Check | How |
|---|---|
| The job runs the whole pipeline and publishes the right objects | The Lambda handler run on real HinGE against a mocked S3 (moto): 8/8 stages, every run file, and the 10 warehouse tables, with `raw_records` holding 4,799 rows |
| The Lambda package works as Lambda runs it | `deploy/aws/package.py` built the zip (74 files, 0.3 MB), unzipped read-only into a clean Python 3.12 with only boto3, started from `/`. The pipeline passed and published |
| The Athena SQL is right | All 27 statements from `deploy/aws/athena.py` parsed as Athena SQL; the six views run in DuckDB on the job's real output return the expected numbers |
| The deploy script's commands are right | Every `aws` operation, option and waiter checked against the AWS service definitions; `shellcheck` clean |
| Tests | `tests/test_cloud_etl.py`: publish, failed-run handling, the S3 layout for Athena, the packaged Lambda from a read-only copy, the Athena statements, plus the Google Cloud sink |

Not checkable without an account: the deployment itself. `deploy.sh` ends by running the
function and querying Athena, so its last step is that check. It passed on 8 December 2026
(see *Deployed*, above).

## Files

| File | What it is |
|---|---|
| `cloud/etl_job.py` | The job: runs the pipeline, then publishes to S3 (AWS) or Cloud Storage + BigQuery (Google Cloud) |
| `cloud/aws_lambda.py` | The Lambda entry point |
| `deploy/aws/deploy.sh`, `teardown.sh` | Create and deploy everything on AWS; remove it all |
| `deploy/aws/package.py` | Builds the Lambda zip |
| `deploy/aws/athena.py`, `views.sql` | The Athena tables and dashboard views |
| `tests/test_cloud_etl.py` | Tests |

## Alternative: Google Cloud

The same job also deploys to Google Cloud:
- Cloud Scheduler starts a Cloud Run job, a container built from `Dockerfile`;
- the job publishes to Cloud Storage and BigQuery;
- six BigQuery views (`deploy/gcp/views.sql`) feed a Looker Studio dashboard.

From Cloud Shell, in a project with billing: `bash deploy/gcp/deploy.sh PROJECT_ID`. Remove it
with `bash deploy/gcp/teardown.sh PROJECT_ID`. The container was built and run with the
pipeline passing inside it, and the BigQuery views were checked the same way as the Athena
ones.

The GitHub Actions workflow (`.github/workflows/pipeline.yml`) still runs every night as a CI
gate on the code. The cloud job is the deployed ETL that keeps the warehouse up to date.
