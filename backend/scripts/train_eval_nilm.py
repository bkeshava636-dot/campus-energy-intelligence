"""
Reproducible NILM Training & Evaluation Script.

Usage (from backend/):
    python -m scripts.train_eval_nilm --agg path/to/agg.csv --gt path/to/gt.csv --source-type simulated --freq 10s
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import pandas as pd

from ml.evaluation.metrics import evaluate_nilm
from ml.nilm.models import FhmmNilmModel, Seq2PointNilmModel, ThresholdNilmModel
from ml.nilm.preprocessing import align_and_resample, chronological_split, validate_power_dataframe


def run_nilm_experiment(
    agg_csv: str | Path,
    gt_csv: str | Path,
    source_type: str = "simulated",
    freq: str = "10s",
    train_ratio: float = 0.7,
) -> dict:
    agg_raw = pd.read_csv(agg_csv)
    gt_raw = pd.read_csv(gt_csv)

    agg_valid, agg_report = validate_power_dataframe(agg_raw, ts_col="ts", power_cols=["total_power_w"])
    gt_valid, gt_report = validate_power_dataframe(gt_raw, ts_col="ts")

    agg_aligned, gt_aligned = align_and_resample(agg_valid, gt_valid, ts_col="ts", freq=freq)
    if gt_aligned is None or len(agg_aligned) < 10:
        raise ValueError("Insufficient aligned samples for training and evaluation.")

    agg_train, agg_test = chronological_split(agg_aligned, train_ratio=train_ratio)
    gt_train, gt_test = chronological_split(gt_aligned, train_ratio=train_ratio)

    results = {}
    for model in (ThresholdNilmModel(), FhmmNilmModel(), Seq2PointNilmModel(epochs=15)):
        model.fit(agg_train["total_power_w"].to_numpy(), gt_train)
        pred_test = model.predict(agg_test["total_power_w"].to_numpy())
        metrics = evaluate_nilm(gt_test, pred_test, agg_test["total_power_w"].to_numpy())
        results[model.name] = metrics

    return {
        "source_type": source_type,
        "freq": freq,
        "train_samples": len(agg_train),
        "test_samples": len(agg_test),
        "validation_reports": {"aggregate": agg_report, "ground_truth": gt_report},
        "models": results,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Train and evaluate NILM models on chronological splits.")
    parser.add_argument("--agg", required=True, help="Path to aggregate CSV (columns: ts, total_power_w)")
    parser.add_argument("--gt", required=True, help="Path to ground-truth CSV (columns: ts, ac, lighting, ...)")
    parser.add_argument("--source-type", default="simulated", choices=["simulated", "combed", "real_hybrid"])
    parser.add_argument("--freq", default="10s")
    parser.add_argument("--train-ratio", type=float, default=0.7)
    args = parser.parse_args()

    output = run_nilm_experiment(args.agg, args.gt, args.source_type, args.freq, args.train_ratio)
    print(json.dumps(output, indent=2))


if __name__ == "__main__":
    main()
