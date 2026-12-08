#!/usr/bin/env bash
# Deploy the automated ETL pipeline to Google Cloud, end to end, in one command.
#
#   bash deploy/gcp/deploy.sh PROJECT_ID
#
# Run it in Cloud Shell (console.cloud.google.com -> the >_ button), from a clone
# of this repository. Cloud Shell is already signed in, so no key is ever made or
# handled. Safe to run again: every step checks whether its resource exists first.
#
# What it creates (docs/cloud_deployment.md has the diagram and the reasons):
#   Cloud Storage bucket   gs://PROJECT_ID-lrcs-etl   every run's outputs
#   BigQuery dataset       lrcs                       the warehouse and run history
#   Service account        lrcs-etl                   the job's identity, least privilege
#   Cloud Run job          lrcs-etl                   the pipeline, in a container
#   Cloud Scheduler job    lrcs-etl-nightly           starts it every day at 06:17 UTC
# then runs the job once, and creates the dashboard views over its results.
#
# Optional environment overrides: REGION (us-west1), BUCKET, BQ_DATASET (lrcs),
# SCHEDULE ("17 6 * * *", UTC).

set -euo pipefail

PROJECT="${1:-$(gcloud config get-value project 2>/dev/null)}"
[ -n "$PROJECT" ] || { echo "usage: bash deploy/gcp/deploy.sh PROJECT_ID"; exit 2; }
REGION="${REGION:-us-west1}"
BUCKET="${BUCKET:-${PROJECT}-lrcs-etl}"
DATASET="${BQ_DATASET:-lrcs}"
SCHEDULE="${SCHEDULE:-17 6 * * *}"
JOB="lrcs-etl"
SCHEDULER_JOB="lrcs-etl-nightly"
SA_NAME="lrcs-etl"
SA="${SA_NAME}@${PROJECT}.iam.gserviceaccount.com"
HERE="$(cd "$(dirname "$0")" && pwd)"
ROOT="$(cd "$HERE/../.." && pwd)"
COMMIT="$(git -C "$ROOT" rev-parse --short HEAD 2>/dev/null || echo unknown)"

step() { printf '\n== %s\n' "$*"; }

step "Project ${PROJECT}, region ${REGION}, commit ${COMMIT}"
gcloud config set project "$PROJECT" >/dev/null
PROJECT_NUMBER="$(gcloud projects describe "$PROJECT" --format='value(projectNumber)')"

step "1/8  Enable the APIs (first time: about a minute)"
gcloud services enable run.googleapis.com cloudbuild.googleapis.com \
  artifactregistry.googleapis.com cloudscheduler.googleapis.com \
  bigquery.googleapis.com storage.googleapis.com iam.googleapis.com

step "2/8  Cloud Storage bucket gs://${BUCKET}"
gcloud storage buckets describe "gs://${BUCKET}" >/dev/null 2>&1 ||
  gcloud storage buckets create "gs://${BUCKET}" --location="$REGION" --uniform-bucket-level-access

step "3/8  BigQuery dataset ${DATASET}"
bq --project_id="$PROJECT" show --dataset "${PROJECT}:${DATASET}" >/dev/null 2>&1 ||
  bq --project_id="$PROJECT" --location=US mk -d \
    --description "LRCS data pipeline: warehouse tables and ETL run history" "${PROJECT}:${DATASET}"

step "4/8  Service account ${SA}, with only what the job needs"
gcloud iam service-accounts describe "$SA" >/dev/null 2>&1 ||
  gcloud iam service-accounts create "$SA_NAME" --display-name "LRCS ETL job"
# A new service account can take a few seconds to be visible to IAM.
for _ in 1 2 3 4 5 6; do
  gcloud iam service-accounts describe "$SA" >/dev/null 2>&1 && break; sleep 5
done
gcloud storage buckets add-iam-policy-binding "gs://${BUCKET}" \
  --member "serviceAccount:${SA}" --role roles/storage.objectAdmin >/dev/null
for role in roles/bigquery.dataEditor roles/bigquery.jobUser; do
  gcloud projects add-iam-policy-binding "$PROJECT" --member "serviceAccount:${SA}" \
    --role "$role" --condition=None >/dev/null
done
# Building from source runs as the project's default compute account; Cloud Run's
# source-deploy guide grants it the Cloud Run Builder role.
gcloud projects add-iam-policy-binding "$PROJECT" \
  --member "serviceAccount:${PROJECT_NUMBER}-compute@developer.gserviceaccount.com" \
  --role roles/run.builder --condition=None >/dev/null

step "5/8  Build the container and deploy the Cloud Run job ${JOB} (first time: 3-5 minutes)"
cd "$ROOT"
gcloud run jobs deploy "$JOB" --source . --region "$REGION" --quiet \
  --service-account "$SA" \
  --set-env-vars "BUCKET=${BUCKET},BQ_DATASET=${DATASET},GIT_COMMIT=${COMMIT}" \
  --task-timeout 20m --max-retries 1 --memory 2Gi --cpu 1

step "6/8  Cloud Scheduler: run it every day at '${SCHEDULE}' UTC"
gcloud run jobs add-iam-policy-binding "$JOB" --region "$REGION" \
  --member "serviceAccount:${SA}" --role roles/run.invoker >/dev/null
URI="https://run.googleapis.com/v2/projects/${PROJECT}/locations/${REGION}/jobs/${JOB}:run"
if gcloud scheduler jobs describe "$SCHEDULER_JOB" --location "$REGION" >/dev/null 2>&1; then
  ACTION=update
else
  ACTION=create
fi
gcloud scheduler jobs "$ACTION" http "$SCHEDULER_JOB" --location "$REGION" \
  --schedule "$SCHEDULE" --time-zone "Etc/UTC" --uri "$URI" --http-method POST \
  --oauth-service-account-email "$SA"

step "7/8  Run the job once now, and wait for it (about a minute)"
gcloud run jobs execute "$JOB" --region "$REGION" --wait

step "8/8  Dashboard views in BigQuery"
sed -e "s/PROJECT_ID/${PROJECT}/g" -e "s/DATASET/${DATASET}/g" "$HERE/views.sql" |
  bq --project_id="$PROJECT" query --use_legacy_sql=false >/dev/null
bq --project_id="$PROJECT" query --use_legacy_sql=false --format=pretty \
  "SELECT run_id, passed, failed_stage, total_seconds, records_kept, train, dev, test
   FROM \`${PROJECT}.${DATASET}.v_run_history\` LIMIT 5"

cat <<EOF

Deployed. The pipeline now runs by itself every day at ${SCHEDULE} (UTC).

  Cloud Run job      https://console.cloud.google.com/run/jobs/details/${REGION}/${JOB}/executions?project=${PROJECT}
  Scheduler          https://console.cloud.google.com/cloudscheduler?project=${PROJECT}
  Storage            https://console.cloud.google.com/storage/browser/${BUCKET}?project=${PROJECT}
  BigQuery           https://console.cloud.google.com/bigquery?project=${PROJECT}&ws=!1m4!1m3!3m2!1s${PROJECT}!2s${DATASET}
  Run it now         gcloud run jobs execute ${JOB} --region ${REGION} --wait
  Dashboard          docs/cloud_deployment.md, "Dashboard" (Looker Studio over the v_* views)
  Remove everything  bash deploy/gcp/teardown.sh ${PROJECT}
EOF
