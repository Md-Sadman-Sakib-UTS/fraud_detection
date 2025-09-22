#!/usr/bin/env bash
set -euo pipefail

REGION=${REGION:-ap-southeast-2}
ACCOUNT_ID=$(aws sts get-caller-identity --query Account --output text)

aws budgets create-budget \
  --account-id "$ACCOUNT_ID" \
  --budget '{"BudgetName":"fraudwatch-20usd","BudgetLimit":{"Amount":"20","Unit":"USD"},"TimeUnit":"MONTHLY","BudgetType":"COST"}'

if [[ -z "${BUDGET_ALERT_EMAIL:-}" ]]; then
  echo "⚠️  Set BUDGET_ALERT_EMAIL to receive notifications." >&2
  exit 0
fi

aws budgets create-notification \
  --account-id "$ACCOUNT_ID" \
  --budget-name "fraudwatch-20usd" \
  --notification '{"NotificationType":"FORECASTED","ComparisonOperator":"GREATER_THAN","Threshold":100,"ThresholdType":"PERCENTAGE"}' \
  --subscribers "[{\"SubscriptionType\":\"EMAIL\",\"Address\":\"$BUDGET_ALERT_EMAIL\"}]"

echo "✅ Budget fraudwatch-20usd created (20 USD/month)."
