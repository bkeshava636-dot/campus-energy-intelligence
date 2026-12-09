"""
Reproducible Demand Forecasting Training & Evaluation Script.

Usage (from backend/):
    python -m scripts.train_eval_forecast --input path/to/hourly_kwh.csv --test-hours 168
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import pandas as pd

from ml.forecasting.models import predict_next_day_24h, train_and_evaluate_forecasters


def run_forecast_experiment(csv_path: str | Path, test_hours: int = 24 * 7) -> dict:
    df = pd.read_csv(csv_path)
    df["ts"] = pd.to_datetime(df["ts"], utc=True)
    _, metrics, test_df = train_and_evaluate_forecasters(df, test_hours=test_hours)
    next_day = predict_next_day_24h(df)
    return {
        "total_hourly_rows": len(df),
        "held_out_test_hours": len(test_df),
        "metrics": metrics,
        "next_day_total_lightgbm_kwh": round(float(next_day["lightgbm_kwh"].sum()), 2),
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Train and evaluate demand forecasters.")
    parser.add_argument("--input", required=True, help="CSV with columns: ts, kwh")
    parser.add_argument("--test-hours", type=int, default=168)
    args = parser.parse_args()
    print(json.dumps(run_forecast_experiment(args.input, args.test_hours), indent=2))


if __name__ == "__main__":
    main()
