# FraudWatch — Serverless Fraud Scoring

FraudWatch demonstrates end-to-end training and deployment of a credit-card fraud scoring pipeline on AWS. It trains a scikit-learn model, serves it with SageMaker Serverless behind an API Gateway + Lambda proxy, and ships a static React UI—low idle cost is a nice side effect, but the focus is proving the full MLOps flow.

## Stack
- Model: `RandomForestClassifier` (scikit-learn 1.2.1) packaged with `model_meta.json` for feature order + decision threshold
- Serving: SageMaker Serverless endpoint invoked by a Lambda proxy behind API Gateway HTTP API
- Frontend: Vite/React TypeScript single-page app hosted from an S3 website bucket
- IaC: AWS CDK (TypeScript) defines the endpoint, Lambda proxy, and HTTP API

## Repository
```
mlops/
├─ data/raw/creditcard.csv
├─ model/                      # model.joblib, inference code, packaged tar.gz
├─ lambdas/predict_proxy/      # Lambda handler
├─ infra/                      # CDK app (TypeScript)
└─ frontend/app/fraudwatch-ui  # Vite/React UI
```

## Deploy
Prerequisites: AWS CLI with credentials, Node.js 18+, npm, and jq.

### 1. Package the model artifact
```bash
export REGION=ap-southeast-2
export MODEL_BUCKET=fraudwatch-18133

cd model
rm -f model.tar.gz

# Bundle the trained model, metadata, and inference handler
tar -czf model.tar.gz --exclude='__pycache__' model.joblib model_meta.json code/
aws s3 cp model.tar.gz s3://$MODEL_BUCKET/models/fraud/model.tar.gz --region $REGION
cd ..
```

### 2. Deploy the backend (SageMaker + Lambda + API)
```bash
cd infra
export CDK_DEFAULT_REGION=$REGION
export CDK_DEFAULT_ACCOUNT=$(aws sts get-caller-identity --query Account --output text)

npm install
npx aws-cdk@2 bootstrap aws://$CDK_DEFAULT_ACCOUNT/$CDK_DEFAULT_REGION
npx aws-cdk@2 deploy --require-approval never \
  -c DataBucket=$MODEL_BUCKET \
  -c ModelKey=models/fraud/model.tar.gz
cd ..
```

Record the `ApiUrl` output (`.../predict`) and SageMaker endpoint name.

### 3. Build and publish the frontend
```bash
cd frontend/app/fraudwatch-ui
cp .env.example .env
# edit VITE_API_URL to match the ApiUrl output (ends with /predict)

npm install
npm run build
cd ../../..

export SITE_BUCKET=fraudwatch-18133-website
aws s3 mb s3://$SITE_BUCKET --region $REGION || true
aws s3 website s3://$SITE_BUCKET --index-document index.html --error-document index.html
aws s3 sync frontend/app/fraudwatch-ui/dist/ s3://$SITE_BUCKET --delete
```

Open `http://$SITE_BUCKET.s3-website-$REGION.amazonaws.com` to use the UI.

## API contract
### Request
```json
{
  "V1": -1.2,
  "V2": 0.1,
  "V3": 2.3,
  "V4": 1.0,
  "V5": -0.3,
  "Amount": 100,
  "Time": 3600
}
```
Missing `V6..V28` default to `0.0`; the proxy derives `Amount_log` and `Hour`.

### Response
```json
{
  "scores": [0.12],
  "threshold": 0.47,
  "decisions": ["OK"]
}
```

## Teardown
```bash
cd infra && npx aws-cdk@2 destroy --force && cd ..
aws s3 rm s3://$SITE_BUCKET --recursive
aws s3 rb s3://$SITE_BUCKET
```
