# AWS setup to deploy this app on Lambda

This project deploys a Streamlit app to AWS Lambda using a container image in ECR.

## 1) Grant deploy permissions to your IAM user

Your current user is:

- `arn:aws:iam::624603752971:user/shivam.gaind`

Ask an AWS admin to attach this inline policy to your user (or equivalent least-privilege managed policy):

```json
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Sid": "ECRPushPull",
      "Effect": "Allow",
      "Action": [
        "ecr:GetAuthorizationToken",
        "ecr:BatchCheckLayerAvailability",
        "ecr:CompleteLayerUpload",
        "ecr:CreateRepository",
        "ecr:DescribeRepositories",
        "ecr:InitiateLayerUpload",
        "ecr:PutImage",
        "ecr:UploadLayerPart"
      ],
      "Resource": "*"
    },
    {
      "Sid": "LambdaDeploy",
      "Effect": "Allow",
      "Action": [
        "lambda:CreateFunction",
        "lambda:GetFunction",
        "lambda:UpdateFunctionCode",
        "lambda:CreateFunctionUrlConfig",
        "lambda:GetFunctionUrlConfig",
        "lambda:AddPermission"
      ],
      "Resource": "*"
    },
    {
      "Sid": "PassLambdaRole",
      "Effect": "Allow",
      "Action": [
        "iam:PassRole"
      ],
      "Resource": "arn:aws:iam::624603752971:role/baseplate-lambda-exec-role"
    }
  ]
}
```

## 2) Create Lambda execution role (one-time)

If role `baseplate-lambda-exec-role` does not exist, ask admin to create it or run as an account with IAM rights:

```bash
aws iam create-role \
  --role-name baseplate-lambda-exec-role \
  --assume-role-policy-document '{"Version":"2012-10-17","Statement":[{"Effect":"Allow","Principal":{"Service":"lambda.amazonaws.com"},"Action":"sts:AssumeRole"}]}'

aws iam attach-role-policy \
  --role-name baseplate-lambda-exec-role \
  --policy-arn arn:aws:iam::aws:policy/service-role/AWSLambdaBasicExecutionRole
```

Role ARN:

- `arn:aws:iam::624603752971:role/baseplate-lambda-exec-role`

## 3) Deploy from this project directory

```bash
cd /Users/shivam/baseplate_web

AWS_REGION=us-east-1 \
AWS_ACCOUNT_ID=624603752971 \
FUNCTION_NAME=baseplate-web \
IMAGE_NAME=baseplate-web \
IMAGE_TAG=latest \
LAMBDA_ROLE_ARN=arn:aws:iam::624603752971:role/baseplate-lambda-exec-role \
./deploy_lambda.sh
```

## 4) Open app URL

After successful deploy, script prints the Lambda Function URL.
