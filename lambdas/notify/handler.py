"""Send manual approval notifications with Step Functions task tokens."""

from __future__ import annotations

import json
from typing import Any, Dict


def lambda_handler(event: Dict[str, Any], _context: Any) -> Dict[str, Any]:
    """Placeholder that would normally publish an SNS or email notification."""
    task_token = event.get("taskToken", "")
    message = {
        "subject": "FraudWatch model approval required",
        "taskToken": task_token,
    }
    # In production, push the message to SNS or another channel.
    return {
        "stage": "notify",
        "message": message,
    }
