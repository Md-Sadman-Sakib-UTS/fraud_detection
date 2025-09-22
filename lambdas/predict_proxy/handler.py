"""Lambda proxy that forwards API requests to the SageMaker endpoint."""

from __future__ import annotations

import json
import os
from typing import Any, Dict

import boto3
from botocore.exceptions import BotoCoreError, ClientError

RUNTIME = boto3.client("sagemaker-runtime")
ENDPOINT_NAME_ENV = "ENDPOINT_NAME"


def handler(event: Dict[str, Any], _context: Any) -> Dict[str, Any]:
    """Proxy REST requests to the configured SageMaker endpoint."""
    body = event.get("body") or "{}"
    endpoint_name = event.get("endpoint") or os.environ.get(ENDPOINT_NAME_ENV)

    if not endpoint_name:
        return {
            "statusCode": 500,
            "headers": {"Content-Type": "application/json"},
            "body": json.dumps({"message": "Endpoint name not configured"}),
        }

    try:
        response = RUNTIME.invoke_endpoint(
            EndpointName=endpoint_name,
            ContentType="application/json",
            Body=body,
            Accept="application/json",
        )
    except (ClientError, BotoCoreError) as exc:
        return {
            "statusCode": 502,
            "headers": {"Content-Type": "application/json"},
            "body": json.dumps({
                "message": "Failed to invoke SageMaker endpoint",
                "error": str(exc),
            }),
        }

    payload = response["Body"].read().decode("utf-8")
    return {
        "statusCode": 200,
        "headers": {"Content-Type": "application/json"},
        "body": payload,
    }
