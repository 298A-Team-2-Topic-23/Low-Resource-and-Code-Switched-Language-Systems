-- Dashboard views over the ETL job's BigQuery tables (cloud/etl_job.py).
-- deploy/gcp/deploy.sh replaces PROJECT_ID and DATASET and runs this file after
-- the job's first run, when the tables it reads exist. Looker Studio connects to
-- these views; docs/cloud_deployment.md says how.

-- Every run, newest first: did it pass, where did it stop, how long, how much data.
CREATE OR REPLACE VIEW `PROJECT_ID.DATASET.v_run_history` AS
SELECT run_id, started_at, finished_at, mode, passed, failed_stage, total_seconds,
       records_ingested, records_kept, train, dev, test, leakage_gate_passed,
       git_commit, gcs_prefix
FROM `PROJECT_ID.DATASET.etl_runs`
ORDER BY started_at DESC;

-- Pipeline health per day: runs, passes, failures, typical duration.
CREATE OR REPLACE VIEW `PROJECT_ID.DATASET.v_daily_health` AS
SELECT DATE(started_at) AS run_date,
       COUNT(*) AS runs,
       COUNTIF(passed) AS passed_runs,
       COUNTIF(NOT passed) AS failed_runs,
       ROUND(AVG(total_seconds), 2) AS avg_seconds
FROM `PROJECT_ID.DATASET.etl_runs`
GROUP BY run_date
ORDER BY run_date DESC;

-- How long each stage takes, and how often it passes, across all runs.
CREATE OR REPLACE VIEW `PROJECT_ID.DATASET.v_stage_performance` AS
SELECT stage_order, stage,
       COUNT(*) AS runs,
       COUNTIF(status = 'passed') AS passed,
       COUNTIF(status = 'FAILED') AS failed,
       ROUND(AVG(seconds), 3) AS avg_seconds,
       ROUND(MAX(seconds), 3) AS max_seconds
FROM `PROJECT_ID.DATASET.etl_stage_runs`
GROUP BY stage_order, stage
ORDER BY stage_order;

-- Records at each stage of the latest passing run: the funnel.
CREATE OR REPLACE VIEW `PROJECT_ID.DATASET.v_rows_per_stage` AS
SELECT 1 AS stage_order, 'raw' AS stage, COUNT(*) AS records FROM `PROJECT_ID.DATASET.raw_records`
UNION ALL SELECT 2, 'preprocessed', COUNT(*) FROM `PROJECT_ID.DATASET.preprocessed_records`
UNION ALL SELECT 3, 'transformed', COUNT(*) FROM `PROJECT_ID.DATASET.transformed_records`
UNION ALL SELECT 4, 'prepared', COUNT(*) FROM `PROJECT_ID.DATASET.prepared_records`;

-- What each cleaning filter removed, in the order the filters run.
CREATE OR REPLACE VIEW `PROJECT_ID.DATASET.v_attrition` AS
SELECT filter_order, filter_name, rows_in, removed, rows_out, pct_removed
FROM `PROJECT_ID.DATASET.attrition`
ORDER BY filter_order;

-- Train / dev / test sizes and their share of the kept records.
CREATE OR REPLACE VIEW `PROJECT_ID.DATASET.v_split_sizes` AS
SELECT split, COUNT(*) AS records,
       ROUND(100 * COUNT(*) / SUM(COUNT(*)) OVER (), 2) AS pct_of_kept
FROM `PROJECT_ID.DATASET.prepared_records`
GROUP BY split;
