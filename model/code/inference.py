"""SageMaker inference entrypoint for FraudWatch (simple contract).

Input JSON:
- Single object or list of objects.
- Each object should include raw fields: Amount, Time, and V1..V28 (floats).

This handler computes:
  Amount_log = log1p(Amount)
  Hour       = (Time // 3600) % 24

It then builds a DataFrame in the exact feature order used at training.
If ../model_meta.json exists, it uses meta["features"]; otherwise it defaults to:
[V1..V28] + ["Amount_log", "Hour"].

Output JSON:
{
  "scores": [ ...probability_of_fraud... ],
  "threshold": <float>,         # included if available in meta
  "decisions": ["FRAUD"|"OK"]   # included if threshold available
}
"""
from __future__ import annotations

import json
import os
from typing import Any, Dict, List, Optional

import joblib
import numpy as np
import pandas as pd

MODEL_FILENAME = "model.joblib"
META_FILENAME = "model_meta.json"

_FEATURE_ORDER: Optional[List[str]] = None
_THRESHOLD: Optional[float] = None


def _default_feature_order() -> List[str]:
    return [f"V{i}" for i in range(1, 29)] + ["Amount_log", "Hour"]


def _add_simple_features(df: pd.DataFrame) -> pd.DataFrame:
    out = df.copy()
    if "Amount" in out.columns:
        out["Amount_log"] = np.log1p(out["Amount"])
    if "Time" in out.columns:
        out["Hour"] = ((out["Time"] // 3600) % 24).astype(int)
    # ensure V1..V28 exist
    for v in [f"V{i}" for i in range(1, 29)]:
        if v not in out.columns:
            out[v] = 0.0
    return out


def _ensure_order(df: pd.DataFrame) -> pd.DataFrame:
    cols = _FEATURE_ORDER or _default_feature_order()
    # add any missing columns with zeros, then reorder
    for c in cols:
        if c not in df.columns:
            df[c] = 0.0
    return df.reindex(columns=cols)


def model_fn(model_dir: str):
    """Load the trained sklearn model and (optionally) meta for features/threshold."""
    global _FEATURE_ORDER, _THRESHOLD
    model_path = os.path.join(model_dir, MODEL_FILENAME)
    model = joblib.load(model_path)

    # try to load meta for features + threshold
    meta_path = os.path.join(model_dir, META_FILENAME)
    if os.path.exists(meta_path):
        try:
            with open(meta_path, "r") as f:
                meta = json.load(f)
            if isinstance(meta.get("features"), list) and meta["features"]:
                _FEATURE_ORDER = list(meta["features"])
            _THRESHOLD = float(meta.get("threshold")) if "threshold" in meta else None
        except Exception:
            # fall back silently if meta cannot be read
            pass

    return model


def input_fn(request_body: str, request_content_type: str):
    """Accept JSON payload with raw fields OR a 'features' array (backward-compat)."""
    if request_content_type != "application/json":
        raise ValueError(f"Unsupported content type: {request_content_type}")

    payload = json.loads(request_body)

    # Backward-compat: allow {"features": [[...], ...]}
    if isinstance(payload, dict) and "features" in payload:
        arr = np.array(payload["features"], dtype=float)
        if arr.ndim == 1:
            arr = arr.reshape(1, -1)
        cols = _FEATURE_ORDER or _default_feature_order()
        # If fewer columns are provided, pad missing ones with zeros
        df = pd.DataFrame(arr, columns=cols[:arr.shape[1]])
        for c in cols:
            if c not in df.columns:
                df[c] = 0.0
        return df[cols]

    # Normal flow: single object or list of objects with raw keys
    rows = payload if isinstance(payload, list) else [payload]
    df_raw = pd.DataFrame(rows)
    df_feat = _add_simple_features(df_raw)
    df_feat = _ensure_order(df_feat)
    return df_feat


def predict_fn(features: pd.DataFrame, model) -> Dict[str, Any]:
    """Return probability scores (and decisions if threshold is available)."""
    proba = model.predict_proba(features)[:, 1]
    result: Dict[str, Any] = {"scores": proba.tolist()}
    if _THRESHOLD is not None:
        result["threshold"] = _THRESHOLD
        result["decisions"] = ["FRAUD" if p >= _THRESHOLD else "OK" for p in proba]
    return result


def output_fn(prediction: Dict[str, Any], accept: str):
    """Serialize predictions to JSON for the API Gateway client."""
    if accept and accept != "application/json":
        raise ValueError(f"Unsupported accept type: {accept}")
    return json.dumps(prediction), "application/json"
