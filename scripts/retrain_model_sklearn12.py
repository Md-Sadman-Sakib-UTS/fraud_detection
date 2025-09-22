#!/usr/bin/env python3
"""Retrain the RandomForest model using scikit-learn 1.2.x for SageMaker compatibility."""
from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestClassifier
from sklearn.metrics import precision_recall_curve
from sklearn.model_selection import train_test_split

ROOT = Path(__file__).resolve().parents[1]
DATA_PATH = ROOT / "data" / "raw" / "creditcard.csv"
MODEL_DIR = ROOT / "model"

FEATURES = [f"V{i}" for i in range(1, 29)] + ["Amount_log", "Hour"]


def simple_features(frame: pd.DataFrame) -> pd.DataFrame:
    """Derive Amount_log + Hour and return columns in the expected order."""
    out = frame.copy()
    if "Amount" not in out:
        raise ValueError("Input frame must include 'Amount'")
    out["Amount_log"] = np.log1p(out["Amount"])

    if "Time" in out:
        out["Hour"] = ((out["Time"] // 3600) % 24).astype(int)
    else:
        out["Hour"] = 0

    for v in [f"V{i}" for i in range(1, 29)]:
        if v not in out:
            out[v] = 0.0

    return out[FEATURES]


def choose_threshold_max_f1(y_true: np.ndarray, proba: np.ndarray) -> tuple[float, float]:
    """Return the probability threshold that maximises F1 on validation."""
    precision, recall, thresholds = precision_recall_curve(y_true, proba)
    if len(thresholds) == 0:
        return 0.5, 0.0
    f1 = np.zeros_like(thresholds)
    valid = (precision[:-1] + recall[:-1]) > 0
    f1[valid] = 2 * precision[:-1][valid] * recall[:-1][valid] / (precision[:-1][valid] + recall[:-1][valid])
    best_idx = int(np.argmax(f1))
    return float(thresholds[best_idx]), float(f1[best_idx])


def main() -> None:
    if not DATA_PATH.exists():
        raise FileNotFoundError(f"Dataset not found at {DATA_PATH}")

    df = pd.read_csv(DATA_PATH)
    if "Class" not in df.columns:
        raise ValueError("Expected 'Class' column with fraud labels")

    df["Class"] = df["Class"].astype(int)
    X_full = simple_features(df)
    y_full = df["Class"].to_numpy()

    X_train, X_temp, y_train, y_temp = train_test_split(
        X_full, y_full, test_size=0.30, stratify=y_full, random_state=42
    )
    X_val, X_test, y_val, y_test = train_test_split(
        X_temp, y_temp, test_size=0.50, stratify=y_temp, random_state=42
    )

    print("Train/Val/Test sizes:", X_train.shape, X_val.shape, X_test.shape)

    rf = RandomForestClassifier(
        n_estimators=400,
        max_depth=None,
        min_samples_leaf=1,
        max_features="sqrt",
        n_jobs=-1,
        random_state=42,
        class_weight="balanced_subsample",
    )
    rf.fit(X_train, y_train)

    val_proba = rf.predict_proba(X_val)[:, 1]
    threshold, val_f1 = choose_threshold_max_f1(y_val, val_proba)
    print(f"Validation F1={val_f1:.4f} @ threshold={threshold:.6f}")

    MODEL_DIR.mkdir(parents=True, exist_ok=True)
    joblib.dump(rf, MODEL_DIR / "model.joblib")

    meta = {
        "model": "rf",
        "threshold": threshold,
        "features": FEATURES,
        "engineered": {
            "Amount_log": "np.log1p(Amount)",
            "Hour": "(Time // 3600) % 24",
        },
        "split": {"train": 0.70, "val": 0.15, "test": 0.15},
        "saved_at": datetime.utcnow().isoformat() + "Z",
    }

    with open(MODEL_DIR / "model_meta.json", "w") as f:
        json.dump(meta, f, indent=2)

    print("Model and metadata saved under", MODEL_DIR)


if __name__ == "__main__":
    main()
