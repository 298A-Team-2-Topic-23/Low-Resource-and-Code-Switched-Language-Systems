#!/usr/bin/env bash
# Remove everything deploy/aws/deploy.sh created, so nothing is left running or stored.
#
#   bash deploy/aws/teardown.sh
#
# Deletes the schedule, the Lambda function, the Athena database and its table
# definitions, the S3 bucket and everything in it, and the IAM role. Asks first.

set -uo pipefail

REGION="${AWS_REGION:-$(aws configure get region 2>/dev/null || true)}"
export AWS_REGION="$REGION" AWS_DEFAULT_REGION="$REGION"
ACCOUNT="$(aws sts get-caller-identity --query Account --output text)"
BUCKET="${S3_BUCKET:-lrcs-etl-${ACCOUNT}-${REGION}}"

echo "This permanently deletes, in account ${ACCOUNT}, region ${REGION}:"
echo "  rule lrcs-etl-nightly, function lrcs-etl, Athena database lrcs,"
echo "  bucket s3://${BUCKET} and all its contents, IAM role lrcs-etl-lambda"
read -r -p "Type DELETE to confirm: " answer
[ "$answer" = "DELETE" ] || { echo "Not confirmed; nothing deleted."; exit 1; }

aws events remove-targets --rule lrcs-etl-nightly --ids lrcs-etl
aws events delete-rule --name lrcs-etl-nightly
aws lambda delete-function --function-name lrcs-etl
aws glue delete-database --name lrcs 2>/dev/null || true     # the Athena database and its tables
aws s3 rb "s3://${BUCKET}" --force
# The IAM role is global: keep it if the function is still deployed in another region.
OTHER=""
for r in us-east-1 us-east-2 us-west-1 us-west-2 ap-southeast-2 eu-west-1; do
  [ "$r" = "$REGION" ] && continue
  aws lambda get-function --function-name lrcs-etl --region "$r" >/dev/null 2>&1 && OTHER="$OTHER $r"
done
if [ -n "$OTHER" ]; then
  echo "Keeping IAM role lrcs-etl-lambda: the function is still deployed in:$OTHER"
else
  aws iam delete-role-policy --role-name lrcs-etl-lambda --policy-name lrcs-etl-bucket
  aws iam detach-role-policy --role-name lrcs-etl-lambda \
    --policy-arn arn:aws:iam::aws:policy/service-role/AWSLambdaBasicExecutionRole
  aws iam delete-role --role-name lrcs-etl-lambda
fi
echo "Done. CloudWatch keeps the function's old logs; delete /aws/lambda/lrcs-etl there if wanted."
