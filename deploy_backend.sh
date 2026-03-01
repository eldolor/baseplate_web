#!/bin/bash

# Deploy FastAPI backend to AWS Lambda
set -e

# Configuration
AWS_REGION=${AWS_REGION:-us-east-1}
AWS_ACCOUNT_ID=${AWS_ACCOUNT_ID:-624603752971}
FUNCTION_NAME="baseplate-api"
IMAGE_NAME="baseplate-api"
IMAGE_TAG=${IMAGE_TAG:-latest}
LAMBDA_ROLE_ARN=${LAMBDA_ROLE_ARN:-arn:aws:iam::624603752971:role/baseplate-lambda-exec-role}

echo "🚀 Deploying FastAPI Backend to AWS Lambda..."
echo "Region: $AWS_REGION"
echo "Function: $FUNCTION_NAME"

# Login to ECR
echo "📦 Logging into Amazon ECR..."
aws ecr get-login-password --region $AWS_REGION | docker login --username AWS --password-stdin $AWS_ACCOUNT_ID.dkr.ecr.$AWS_REGION.amazonaws.com

# Create ECR repository if it doesn't exist
echo "📦 Creating ECR repository (if needed)..."
aws ecr describe-repositories --repository-names $IMAGE_NAME --region $AWS_REGION 2>/dev/null || \
    aws ecr create-repository --repository-name $IMAGE_NAME --region $AWS_REGION

# Build and push Docker image
echo "🔨 Building Docker image..."
docker buildx build \
    --platform linux/amd64 \
    --provenance=false \
    --sbom=false \
    -t $AWS_ACCOUNT_ID.dkr.ecr.$AWS_REGION.amazonaws.com/$IMAGE_NAME:$IMAGE_TAG \
    -f Dockerfile.api \
    --push \
    .

IMAGE_URI="$AWS_ACCOUNT_ID.dkr.ecr.$AWS_REGION.amazonaws.com/$IMAGE_NAME:$IMAGE_TAG"

# Check if function exists
echo "🔍 Checking if Lambda function exists..."
if aws lambda get-function --function-name $FUNCTION_NAME --region $AWS_REGION 2>/dev/null; then
    echo "♻️  Updating existing Lambda function..."
    aws lambda update-function-code \
        --function-name $FUNCTION_NAME \
        --image-uri $IMAGE_URI \
        --region $AWS_REGION
    
    # Wait for update to complete
    echo "⏳ Waiting for function update..."
    aws lambda wait function-updated-v2 --function-name $FUNCTION_NAME --region $AWS_REGION
    
    # Update configuration
    aws lambda update-function-configuration \
        --function-name $FUNCTION_NAME \
        --timeout 900 \
        --memory-size 3008 \
        --region $AWS_REGION
else
    echo "🆕 Creating new Lambda function..."
    aws lambda create-function \
        --function-name $FUNCTION_NAME \
        --package-type Image \
        --code ImageUri=$IMAGE_URI \
        --role $LAMBDA_ROLE_ARN \
        --timeout 900 \
        --memory-size 3008 \
        --region $AWS_REGION
    
    # Wait for function to be active
    echo "⏳ Waiting for function to be active..."
    aws lambda wait function-active-v2 --function-name $FUNCTION_NAME --region $AWS_REGION
    
    # Create function URL
    echo "🔗 Creating function URL..."
    FUNCTION_URL=$(aws lambda create-function-url-config \
        --function-name $FUNCTION_NAME \
        --auth-type NONE \
        --cors '{"AllowOrigins":["*"],"AllowMethods":["*"],"AllowHeaders":["*"]}' \
        --region $AWS_REGION \
        --query 'FunctionUrl' \
        --output text)
    
    # Add public invoke permission
    echo "🔓 Adding public invoke permission..."
    aws lambda add-permission \
        --function-name $FUNCTION_NAME \
        --statement-id FunctionURLAllowPublicAccess \
        --action lambda:InvokeFunctionUrl \
        --principal "*" \
        --function-url-auth-type NONE \
        --region $AWS_REGION || true
fi

# Get function URL
FUNCTION_URL=$(aws lambda get-function-url-config \
    --function-name $FUNCTION_NAME \
    --region $AWS_REGION \
    --query 'FunctionUrl' \
    --output text)

echo ""
echo "✅ Deployment completed successfully!"
echo ""
echo "📍 API Endpoint: $FUNCTION_URL"
echo ""
echo "Test your API:"
echo "  curl $FUNCTION_URL"
echo "  curl $FUNCTION_URL/health"
echo ""
echo "📝 Update OptimizerViewModel.swift with this URL:"
echo "  private let apiBaseURL = \"${FUNCTION_URL%/}\""
echo ""
