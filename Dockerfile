# The automated ETL job for Google Cloud Run (cloud/etl_job.py).
# Built by deploy/gcp/deploy.sh through `gcloud run jobs deploy --source .`.
FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PYTHONWARNINGS=ignore

WORKDIR /app
COPY cloud/requirements.txt cloud/requirements.txt
RUN pip install --no-cache-dir -r cloud/requirements.txt

# Only what the pipeline needs; .dockerignore keeps data, outputs and git out.
COPY . .

# Runs every stage, then publishes to Cloud Storage and BigQuery. Exits with the
# failing stage's code, so a failed run shows as a failed execution in Cloud Run.
ENTRYPOINT ["python", "cloud/etl_job.py"]
