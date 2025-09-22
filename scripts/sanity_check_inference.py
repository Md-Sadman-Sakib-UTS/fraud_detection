#!/usr/bin/env python3
"""Quick local smoke test for `model/code/inference.py`.

This helper can:
  • Run the model against a row sampled from `data/raw/creditcard.csv` (default).
  • Replay ready-to-paste example payloads (`--example single` or `--example batch`).

Usage examples:
    python scripts/sanity_check_inference.py             # dataset row 0
    python scripts/sanity_check_inference.py --index 541 # first known fraud row
    python scripts/sanity_check_inference.py --example single
    python scripts/sanity_check_inference.py --example batch
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

import pandas as pd

# Ensure the project root is on sys.path so `model.code` can be imported
ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from model.code import inference

DATA_PATH = ROOT / "data/raw/creditcard.csv"
MODEL_DIR = ROOT / "model"

EXAMPLES = {
    "single": {
        "Amount": 125.5,
        "Time": 36000,
        "V1": 0.02,
        "V2": -0.11,
        "V3": 0.0,
        "V4": 0.0,
        "V5": 0.0,
        "V6": 0.0,
        "V7": 0.0,
        "V8": 0.0,
        "V9": 0.0,
        "V10": 0.0,
        "V11": 0.0,
        "V12": 0.0,
        "V13": 0.0,
        "V14": 0.0,
        "V15": 0.0,
        "V16": 0.0,
        "V17": 0.0,
        "V18": 0.0,
        "V19": 0.0,
        "V20": 0.0,
        "V21": 0.0,
        "V22": 0.0,
        "V23": 0.0,
        "V24": 0.0,
        "V25": 0.0,
        "V26": 0.0,
        "V27": 0.0,
        "V28": 0.0,
    },
    "batch": [
        {
            "Amount": 9.99,
            "Time": 1800,
            "V1": 0.0,
            "V2": 0.0,
            "V3": 0.0,
            "V4": 0.0,
            "V5": 0.0,
            "V6": 0.0,
            "V7": 0.0,
            "V8": 0.0,
            "V9": 0.0,
            "V10": 0.0,
            "V11": 0.0,
            "V12": 0.0,
            "V13": 0.0,
            "V14": 0.0,
            "V15": 0.0,
            "V16": 0.0,
            "V17": 0.0,
            "V18": 0.0,
            "V19": 0.0,
            "V20": 0.0,
            "V21": 0.0,
            "V22": 0.0,
            "V23": 0.0,
            "V24": 0.0,
            "V25": 0.0,
            "V26": 0.0,
            "V27": 0.0,
            "V28": 0.0,
        },
        {
            "Amount": 250.0,
            "Time": 43200,
            "V1": 0.1,
            "V2": -0.2,
            "V3": 0.05,
            "V4": 0.0,
            "V5": 0.0,
            "V6": 0.0,
            "V7": 0.0,
            "V8": 0.0,
            "V9": 0.0,
            "V10": 0.0,
            "V11": 0.0,
            "V12": 0.0,
            "V13": 0.0,
            "V14": 0.0,
            "V15": 0.0,
            "V16": 0.0,
            "V17": 0.0,
            "V18": 0.0,
            "V19": 0.0,
            "V20": 0.0,
            "V21": 0.0,
            "V22": 0.0,
            "V23": 0.0,
            "V24": 0.0,
            "V25": 0.0,
            "V26": 0.0,
            "V27": 0.0,
            "V28": 0.0,
        },
    ],
}


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--index",
        type=int,
        default=0,
        help="Row index to sample from the dataset (after dropping the label).",
    )
    parser.add_argument(
        "--example",
        choices=sorted(EXAMPLES.keys()),
        help="Replay one of the canned example payloads instead of sampling the dataset.",
    )
    return parser.parse_args()


def load_sample_row(index: int) -> dict[str, Any]:
    if not DATA_PATH.exists():
        raise FileNotFoundError(f"Dataset not found at {DATA_PATH.resolve()}")

    df = pd.read_csv(DATA_PATH)
    if "Class" in df.columns:
        df = df.drop(columns=["Class"])

    if index < 0 or index >= len(df):
        raise IndexError(f"Index {index} is out of range for dataset of size {len(df)}")

    return df.iloc[index].to_dict()


def run_payload(payload: Any, model) -> None:
    request_body = json.dumps(payload)
    features = inference.input_fn(request_body, "application/json")
    prediction = inference.predict_fn(features, model)
    payload_json, content_type = inference.output_fn(prediction, "application/json")

    print("Payload:\n", json.dumps(payload, indent=2))
    print(f"Response ({content_type}):\n{payload_json}\n")


def main() -> None:
    args = parse_args()
    model = inference.model_fn(str(MODEL_DIR))

    if args.example:
        payload = EXAMPLES[args.example]
        run_payload(payload, model)
        return

    sample = load_sample_row(args.index)
    run_payload(sample, model)


if __name__ == "__main__":
    main()
