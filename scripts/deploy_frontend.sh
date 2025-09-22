#!/usr/bin/env bash
set -euo pipefail

if [[ ! -d "frontend/app/fraudwatch-ui" ]]; then
  echo "Frontend app not found under frontend/app/fraudwatch-ui" >&2
  exit 1
fi

cd frontend/app/fraudwatch-ui

if [[ ! -f .env ]]; then
  echo "⚠️  Missing .env file. Create one with VITE_API_URL=<api-endpoint> before deploying." >&2
  exit 1
fi

npm install
npm run build

if [[ -z "${FW_SITE_BUCKET:-}" ]]; then
  echo "⚠️  FW_SITE_BUCKET environment variable is required." >&2
  echo "    export FW_SITE_BUCKET=<your-static-site-bucket>" >&2
  exit 1
fi

REGION=${REGION:-ap-southeast-2}

aws s3 mb "s3://$FW_SITE_BUCKET" --region "$REGION" 2>/dev/null || true
aws s3 sync dist/ "s3://$FW_SITE_BUCKET" --delete
aws s3 website "s3://$FW_SITE_BUCKET" --index-document index.html --error-document index.html

SITE_URL="http://$FW_SITE_BUCKET.s3-website-$REGION.amazonaws.com"
echo "\n✅ Frontend deployed to $SITE_URL"
