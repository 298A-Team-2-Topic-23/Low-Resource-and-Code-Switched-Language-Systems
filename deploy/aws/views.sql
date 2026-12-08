-- Dashboard views over the ETL warehouse in Athena (cloud/etl_job.py, S3 sink).
-- deploy/aws/athena.py replaces DATABASE and runs each statement; Athena SQL is
-- Trino. The same six views as the Google Cloud version (deploy/gcp/views.sql).

-- Every run, newest first: did it pass, where did it stop, how long, how much data.
CREATE OR REPLACE VIEW DATABASE.v_run_history AS
SELECT run_id,
       -- Athena views cannot hold "timestamp with time zone" columns; the run times
       -- are UTC, so cast to a plain timestamp.
       CAST(from_iso8601_timestamp(started_at) AS timestamp) AS started_at,
       CAST(from_iso8601_timestamp(finished_at) AS timestamp) AS finished_at, mode, passed, failed_stage,
       total_seconds, records_ingested, records_kept, train, dev, test,
       leakage_gate_passed, git_commit, gcs_prefix AS s3_prefix
FROM DATABASE.etl_runs
ORDER BY started_at DESC;

-- Pipeline health per day: runs, passes, failures, typical duration.
CREATE OR REPLACE VIEW DATABASE.v_daily_health AS
SELECT date(from_iso8601_timestamp(started_at)) AS run_date,
       count(*) AS runs,
       count_if(passed) AS passed_runs,
       count_if(NOT passed) AS failed_runs,
       round(avg(total_seconds), 2) AS avg_seconds
FROM DATABASE.etl_runs
GROUP BY date(from_iso8601_timestamp(started_at))
ORDER BY run_date DESC;

-- How long each stage takes, and how often it passes, across all runs.
CREATE OR REPLACE VIEW DATABASE.v_stage_performance AS
SELECT stage_order, stage,
       count(*) AS runs,
       count_if(status = 'passed') AS passed,
       count_if(status = 'FAILED') AS failed,
       round(avg(seconds), 3) AS avg_seconds,
       round(max(seconds), 3) AS max_seconds
FROM DATABASE.etl_stage_runs
GROUP BY stage_order, stage
ORDER BY stage_order;

-- Records at each stage of the latest passing run: the funnel.
CREATE OR REPLACE VIEW DATABASE.v_rows_per_stage AS
SELECT 1 AS stage_order, 'raw' AS stage, count(*) AS records FROM DATABASE.raw_records
UNION ALL SELECT 2, 'preprocessed', count(*) FROM DATABASE.preprocessed_records
UNION ALL SELECT 3, 'transformed', count(*) FROM DATABASE.transformed_records
UNION ALL SELECT 4, 'prepared', count(*) FROM DATABASE.prepared_records;

-- What each cleaning filter removed, in the order the filters run.
CREATE OR REPLACE VIEW DATABASE.v_attrition AS
SELECT filter_order, filter_name, rows_in, removed, rows_out, pct_removed
FROM DATABASE.attrition
ORDER BY filter_order;

-- Train / dev / test sizes and their share of the kept records.
CREATE OR REPLACE VIEW DATABASE.v_split_sizes AS
SELECT "split", count(*) AS records,
       round(100.0 * count(*) / sum(count(*)) OVER (), 2) AS pct_of_kept
FROM DATABASE.prepared_records
GROUP BY "split";
