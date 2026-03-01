#!/usr/bin/env bash
set -euo pipefail

# Required env vars:
#   AWS_REGION      (e.g. us-east-1)
#   AWS_ACCOUNT_ID  (12-digit account id)
# Optional env vars:
#   FUNCTION_NAME   (default: baseplate-web)
#   IMAGE_NAME      (default: baseplate-web)
#   IMAGE_TAG       (default: latest)
#   LAMBDA_ROLE_ARN (required only when creating function)
#
# Example:
#   AWS_REGION=us-east-1 AWS_ACCOUNT_ID=123456789012 ./deploy_lambda.sh

AWS_REGION="${AWS_REGION:?AWS_REGION is required}"
AWS_ACCOUNT_ID="${AWS_ACCOUNT_ID:?AWS_ACCOUNT_ID is required}"
FUNCTION_NAME="${FUNCTION_NAME:-baseplate-web}"
IMAGE_NAME="${IMAGE_NAME:-baseplate-web}"
IMAGE_TAG="${IMAGE_TAG:-latest}"

ECR_URI="${AWS_ACCOUNT_ID}.dkr.ecr.${AWS_REGION}.amazonaws.com/${IMAGE_NAME}:${IMAGE_TAG}"

aws ecr describe-repositories --repository-names "${IMAGE_NAME}" --region "${AWS_REGION}" >/dev/null 2>&1 || \
  aws ecr create-repository --repository-name "${IMAGE_NAME}" --region "${AWS_REGION}" >/dev/null

aws ecr get-login-password --region "${AWS_REGION}" | \
  docker login --username AWS --password-stdin "${AWS_ACCOUNT_ID}.dkr.ecr.${AWS_REGION}.amazonaws.com"

# Build Lambda-compatible single-arch image and push directly to ECR
# (prevents unsupported multi-arch/attestation manifests)
docker buildx build \
  --platform linux/amd64 \
  --provenance=false \
  --sbom=false \
  -f Dockerfile.lambda \
  -t "${ECR_URI}" \
  --push \
  .

if aws lambda get-function --function-name "${FUNCTION_NAME}" --region "${AWS_REGION}" >/dev/null 2>&1; then
  aws lambda update-function-code \
    --function-name "${FUNCTION_NAME}" \
    --image-uri "${ECR_URI}" \
    --region "${AWS_REGION}" >/dev/null
else
  LAMBDA_ROLE_ARN="${LAMBDA_ROLE_ARN:?LAMBDA_ROLE_ARN is required for first-time function creation}"
  aws lambda create-function \
    --function-name "${FUNCTION_NAME}" \
    --package-type Image \
    --code ImageUri="${ECR_URI}" \
    --role "${LAMBDA_ROLE_ARN}" \
    --architectures x86_64 \
    --timeout 900 \
    --memory-size 2048 \
    --region "${AWS_REGION}" >/dev/null
fi

aws lambda create-function-url-config \
  --function-name "${FUNCTION_NAME}" \
  --auth-type NONE \
  --cors AllowOrigins='["*"]' AllowMethods='["GET","POST"]' \
  --region "${AWS_REGION}" >/dev/null 2>&1 || true

aws lambda add-permission \
  --function-name "${FUNCTION_NAME}" \
  --statement-id "FunctionURLAllowPublicAccess" \
  --action lambda:InvokeFunctionUrl \
  --principal "*" \
  --function-url-auth-type NONE \
  --region "${AWS_REGION}" >/dev/null 2>&1 || true

echo
echo "Deployment completed. Function URL:"
aws lambda get-function-url-config --function-name "${FUNCTION_NAME}" --region "${AWS_REGION}" --query FunctionUrl --output text
