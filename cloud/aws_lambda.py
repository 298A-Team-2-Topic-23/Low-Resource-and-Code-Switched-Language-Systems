"""
AWS Lambda entry point for the automated ETL job (handler: cloud.aws_lambda.handler).

An EventBridge rule invokes this every night. It runs cloud/etl_job.py -- the whole
data pipeline, then publishing to S3 for Athena -- and fails the invocation when
the pipeline fails, so a bad night shows as an error in the Lambda console and in
CloudWatch, not as a quiet success.

Lambda's code directory (/var/task) is read-only, and the pipeline writes its data
and outputs next to its code. So the code is copied once per container into
/tmp/app, which is writable, and run from there. A warm container reuses the copy
and clears only the previous run's outputs.

Environment (set by deploy/aws/deploy.sh): S3_BUCKET, GIT_COMMIT, and optionally
ETL_MODE ("hf", the default, or "synthetic" for an offline check).
"""

import importlib.util
import os
import shutil
from pathlib import Path

CODE = Path(__file__).resolve().parent.parent
WORK = Path(os.environ.get("ETL_WORKDIR", "/tmp/app"))


def _workspace():
    if not (WORK / "scripts" / "pipeline.py").exists():
        shutil.copytree(CODE, WORK, dirs_exist_ok=True)
    shutil.rmtree(WORK / "out", ignore_errors=True)      # last run's outputs, already in S3
    return WORK


def handler(event=None, context=None):
    work = _workspace()
    os.chdir(work)
    spec = importlib.util.spec_from_file_location("etl_job", work / "cloud" / "etl_job.py")
    etl = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(etl)
    args = ["--synthetic"] if os.environ.get("ETL_MODE") == "synthetic" else []
    rc = etl.main(args)
    if rc:
        raise RuntimeError("pipeline failed with exit code {}; the run is recorded in "
                           "s3://{}/warehouse/etl_runs/".format(rc, os.environ.get("S3_BUCKET")))
    return {"status": "passed", "bucket": os.environ.get("S3_BUCKET")}
