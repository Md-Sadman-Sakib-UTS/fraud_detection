"""Evaluate model metrics and publish the results to Step Functions."""

from __future__ import annotations

from typing import Any, Dict


def lambda_handler(event: Dict[str, Any], _context: Any) -> Dict[str, Any]:
    """Placeholder that marks the metrics as accepted."""
    return {
        "stage": "evaluate_metrics",
        "metrics": event.get("metrics", {}),
        "approved": True,
    }
