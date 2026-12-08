#!/usr/bin/env bash
# Deploy the automated ETL pipeline to AWS, end to end, in one command.
#
#   bash deploy/aws/deploy.sh
#
# Run it in AWS CloudShell (the >_ icon in the console's top bar), from a clone of
# this repository. CloudShell is already signed in as you and uses the console's
# region, so no access key is ever made or handled. Safe to run again: every step
# checks whether its resource exists first, and updates it if it does.
#
# What it creates (docs/cloud_deployment.md has the diagram and the reasons):
#   S3 bucket          lrcs-etl-ACCOUNT-REGION   every run's files + the warehouse data
#   IAM role           lrcs-etl-lambda           the function's identity: logs + this bucket only
#   Lambda function    lrcs-etl                  the whole pipeline (cloud/aws_lambda.py)
#   EventBridge rule   lrcs-etl-nightly          runs it every day at 06:17 UTC
#   Athena database    lrcs                      tables and dashboard views over the bucket
# then runs the function once and shows the run history from Athena.
#
# Optional environment overrides: AWS_REGION, S3_BUCKET, SCHEDULE.

set -euo pipefail

REGION="${AWS_REGION:-$(aws configure get region 2>/dev/null || true)}"
[ -n "$REGION" ] || { echo "No region: set one in the console's top bar, or export AWS_REGION"; exit 2; }
export AWS_REGION="$REGION" AWS_DEFAULT_REGION="$REGION"
ACCOUNT="$(aws sts get-caller-identity --query Account --output text)"
BUCKET="${S3_BUCKET:-lrcs-etl-${ACCOUNT}-${REGION}}"
SCHEDULE="${SCHEDULE:-cron(17 6 * * ? *)}"
FUNCTION="lrcs-etl"
ROLE="lrcs-etl-lambda"
RULE="lrcs-etl-nightly"
DATABASE="lrcs"
HERE="$(cd "$(dirname "$0")" && pwd)"
ROOT="$(cd "$HERE/../.." && pwd)"
BUILD="$ROOT/build/aws"
COMMIT="$(git -C "$ROOT" rev-parse --short HEAD 2>/dev/null || echo unknown)"

step() { printf '\n== %s\n' "$*"; }
mkdir -p "$BUILD"

step "Account ${ACCOUNT}, region ${REGION}, commit ${COMMIT}"

step "1/7  S3 bucket s3://${BUCKET} (private)"
if ! aws s3api head-bucket --bucket "$BUCKET" 2>/dev/null; then
  if [ "$REGION" = "us-east-1" ]; then
    aws s3api create-bucket --bucket "$BUCKET" >/dev/null
  else
    aws s3api create-bucket --bucket "$BUCKET" \
      --create-bucket-configuration "LocationConstraint=${REGION}" >/dev/null
  fi
fi
aws s3api put-public-access-block --bucket "$BUCKET" --public-access-block-configuration \
  "BlockPublicAcls=true,IgnorePublicAcls=true,BlockPublicPolicy=true,RestrictPublicBuckets=true"

step "2/7  IAM role ${ROLE}: CloudWatch logs, and this bucket only"
cat > "$BUILD/trust.json" <<'EOF'
{"Version": "2012-10-17",
 "Statement": [{"Effect": "Allow", "Principal": {"Service": "lambda.amazonaws.com"},
                "Action": "sts:AssumeRole"}]}
EOF
cat > "$BUILD/bucket-policy.json" <<EOF
{"Version": "2012-10-17",
 "Statement": [
   {"Effect": "Allow", "Action": ["s3:PutObject", "s3:GetObject"],
    "Resource": "arn:aws:s3:::${BUCKET}/*"},
   {"Effect": "Allow", "Action": "s3:ListBucket", "Resource": "arn:aws:s3:::${BUCKET}"}]}
EOF
NEW_ROLE=0
if ! aws iam get-role --role-name "$ROLE" >/dev/null 2>&1; then
  aws iam create-role --role-name "$ROLE" \
    --assume-role-policy-document "file://$BUILD/trust.json" >/dev/null
  NEW_ROLE=1
fi
aws iam attach-role-policy --role-name "$ROLE" \
  --policy-arn arn:aws:iam::aws:policy/service-role/AWSLambdaBasicExecutionRole
aws iam put-role-policy --role-name "$ROLE" --policy-name lrcs-etl-bucket \
  --policy-document "file://$BUILD/bucket-policy.json"
ROLE_ARN="$(aws iam get-role --role-name "$ROLE" --query Role.Arn --output text)"
# A new role takes a few seconds before Lambda is allowed to use it.
[ "$NEW_ROLE" = 1 ] && sleep 12

step "3/7  Lambda package (the pipeline code; no libraries to install)"
python3 "$HERE/package.py" "$BUILD/lambda.zip"

step "4/7  Lambda function ${FUNCTION}"
ENV="Variables={S3_BUCKET=${BUCKET},GIT_COMMIT=${COMMIT}}"
WAIT=function-updated-v2
if aws lambda get-function --function-name "$FUNCTION" >/dev/null 2>&1; then
  aws lambda update-function-code --function-name "$FUNCTION" \
    --zip-file "fileb://$BUILD/lambda.zip" >/dev/null
  aws lambda wait function-updated-v2 --function-name "$FUNCTION"
  aws lambda update-function-configuration --function-name "$FUNCTION" \
    --role "$ROLE_ARN" --handler cloud.aws_lambda.handler --runtime python3.12 \
    --timeout 900 --memory-size 2048 --ephemeral-storage Size=2048 --environment "$ENV" >/dev/null
else
  WAIT=function-active-v2             # a new function becomes Active; an updated one Successful
  for attempt in 1 2 3 4 5; do        # retried while a brand-new role propagates
    if aws lambda create-function --function-name "$FUNCTION" \
        --runtime python3.12 --handler cloud.aws_lambda.handler --role "$ROLE_ARN" \
        --zip-file "fileb://$BUILD/lambda.zip" --timeout 900 --memory-size 2048 \
        --ephemeral-storage Size=2048 --environment "$ENV" \
        --description "LRCS data pipeline: nightly ETL to S3 and Athena" >/dev/null; then
      break
    fi
    [ "$attempt" = 5 ] && { echo "Could not create the function"; exit 1; }
    echo "   waiting for the new role to propagate (${attempt}/5)"; sleep 10
  done
fi
aws lambda wait "$WAIT" --function-name "$FUNCTION"
FUNCTION_ARN="$(aws lambda get-function --function-name "$FUNCTION" \
  --query Configuration.FunctionArn --output text)"

step "5/7  Schedule: EventBridge rule ${RULE}, '${SCHEDULE}' (UTC)"
RULE_ARN="$(aws events put-rule --name "$RULE" --schedule-expression "$SCHEDULE" \
  --description "Runs the LRCS ETL pipeline every night" --query RuleArn --output text)"
aws lambda add-permission --function-name "$FUNCTION" --statement-id "$RULE" \
  --action lambda:InvokeFunction --principal events.amazonaws.com \
  --source-arn "$RULE_ARN" >/dev/null 2>&1 || true      # already granted on a re-run
aws events put-targets --rule "$RULE" --targets "Id=${FUNCTION},Arn=${FUNCTION_ARN}" >/dev/null

step "6/7  Run it once now, and wait (about a minute)"
aws lambda invoke --function-name "$FUNCTION" --cli-read-timeout 0 --log-type Tail \
  --query '[FunctionError, LogResult]' --output text "$BUILD/response.json" > "$BUILD/invoke.txt"
ERROR="$(cut -f1 "$BUILD/invoke.txt")"
cut -f2 "$BUILD/invoke.txt" | base64 --decode | grep -E "PASSED|STOPPED|storage|warehouse|FAILED" || true
if [ "$ERROR" != "None" ]; then
  echo "The run failed: $(cat "$BUILD/response.json")"
  echo "Full log: CloudWatch -> Log groups -> /aws/lambda/${FUNCTION}"
  exit 1
fi

step "7/7  Athena: database ${DATABASE}, tables and dashboard views"
rm -rf "$BUILD/schemas" && mkdir -p "$BUILD/schemas"
aws s3 cp --recursive --quiet "s3://${BUCKET}/warehouse/_schemas/" "$BUILD/schemas/"
python3 "$HERE/athena.py" "$BUILD/schemas" "$BUCKET" "$DATABASE" "$BUILD/athena"
RESULTS="s3://${BUCKET}/athena-results/"
athena() {   # run one statement and wait for it; prints the query id
  local id state
  id="$(aws athena start-query-execution --query-string "$1" --work-group primary \
        --result-configuration "OutputLocation=${RESULTS}" \
        --query QueryExecutionId --output text)"
  while :; do
    state="$(aws athena get-query-execution --query-execution-id "$id" \
             --query QueryExecution.Status.State --output text)"
    case "$state" in
      SUCCEEDED) echo "$id"; return 0 ;;
      FAILED|CANCELLED)
        aws athena get-query-execution --query-execution-id "$id" \
          --query QueryExecution.Status.StateChangeReason --output text >&2
        return 1 ;;
    esac
    sleep 1
  done
}
for f in "$BUILD"/athena/*.sql; do athena "$(cat "$f")" >/dev/null; done
# Every cell as text, '-' for empty: the CLI's table output rejects a row with a null cell
# (a passing run has no failed_stage).
QID="$(athena "SELECT run_id, CAST(passed AS varchar) AS passed,
                      COALESCE(failed_stage, '-') AS failed_stage,
                      COALESCE(CAST(total_seconds AS varchar), '-') AS seconds,
                      COALESCE(CAST(records_kept AS varchar), '-') AS kept,
                      COALESCE(CAST(train AS varchar), '-') AS train,
                      COALESCE(CAST(dev AS varchar), '-') AS dev,
                      COALESCE(CAST(test AS varchar), '-') AS test
               FROM ${DATABASE}.v_run_history LIMIT 5")"
aws athena get-query-results --query-execution-id "$QID" --output table \
  --query 'ResultSet.Rows[*].Data[*].VarCharValue'

C="https://${REGION}.console.aws.amazon.com"
cat <<EOF

Deployed. The pipeline now runs by itself every day (${SCHEDULE}, UTC).

  Lambda function    ${C}/lambda/home?region=${REGION}#/functions/${FUNCTION}
  Schedule           ${C}/events/home?region=${REGION}#/eventbus/default/rules/${RULE}
  S3 bucket          https://s3.console.aws.amazon.com/s3/buckets/${BUCKET}?region=${REGION}
  Athena             ${C}/athena/home?region=${REGION}#/query-editor
  Logs               ${C}/cloudwatch/home?region=${REGION}#logsV2:log-groups/log-group/\$252Faws\$252Flambda\$252F${FUNCTION}
  Run it now         aws lambda invoke --function-name ${FUNCTION} --cli-read-timeout 0 /dev/stdout
  Remove everything  bash deploy/aws/teardown.sh
EOF
