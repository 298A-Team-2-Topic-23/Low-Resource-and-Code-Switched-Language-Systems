#!/usr/bin/env bash
# Remove everything deploy/gcp/deploy.sh created, so nothing is left running or billed.
#
#   bash deploy/gcp/teardown.sh PROJECT_ID
#
# Deletes the scheduler job, the Cloud Run job, the bucket and everything in it,
# the BigQuery dataset and its tables, and the service account. Asks first.

set -uo pipefail

PROJECT="${1:-$(gcloud config get-value project 2>/dev/null)}"
[ -n "$PROJECT" ] || { echo "usage: bash deploy/gcp/teardown.sh PROJECT_ID"; exit 2; }
REGION="${REGION:-us-west1}"
BUCKET="${BUCKET:-${PROJECT}-lrcs-etl}"
DATASET="${BQ_DATASET:-lrcs}"
SA="lrcs-etl@${PROJECT}.iam.gserviceaccount.com"

echo "This permanently deletes, in project ${PROJECT}:"
echo "  scheduler lrcs-etl-nightly, Cloud Run job lrcs-etl, bucket gs://${BUCKET},"
echo "  BigQuery dataset ${DATASET} (all tables), service account ${SA}"
read -r -p "Type the project id to confirm: " answer
[ "$answer" = "$PROJECT" ] || { echo "Not confirmed; nothing deleted."; exit 1; }

gcloud scheduler jobs delete lrcs-etl-nightly --location "$REGION" --project "$PROJECT" --quiet
gcloud run jobs delete lrcs-etl --region "$REGION" --project "$PROJECT" --quiet
gcloud storage rm --recursive "gs://${BUCKET}" --project "$PROJECT"
bq --project_id="$PROJECT" rm -r -f -d "${PROJECT}:${DATASET}"
gcloud iam service-accounts delete "$SA" --project "$PROJECT" --quiet
echo "Done. The container image remains in Artifact Registry (cloud-run-source-deploy);"
echo "delete it there if you want no storage left at all."
