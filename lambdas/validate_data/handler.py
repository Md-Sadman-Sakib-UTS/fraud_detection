"""Validate the incoming dataset before training."""

from __future__ import annotations

from typing import Any, Dict


def lambda_handler(event: Dict[str, Any], _context: Any) -> Dict[str, Any]:
    """Placeholder implementation that simply echoes the received event."""
    return {
        "stage": "validate_data",
        "input": event,
        "valid": True,
    }
