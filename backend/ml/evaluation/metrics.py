"""
Evaluation metrics for NILM and Demand Forecasting.
Computes metrics strictly against isolated ground-truth / held-out test data.
Uses standby-aware active thresholds so always-ON circuits do not receive
artificially inflated Event F1 = 1.0 scores.
"""

from __future__ import annotations

from typing import Dict

import numpy as np
import pandas as pd

TARGET_CATEGORIES = ["ac", "lighting", "lab_equipment", "water_pump"]


def evaluate_nilm(
    gt_df: pd.DataFrame,
    pred_df: pd.DataFrame,
    aggregate_w: np.ndarray,
    on_threshold_w: float = 200.0,
) -> Dict[str, object]:
    per_category: Dict[str, Dict[str, float]] = {}
    total_abs_err = 0.0

    for cat in TARGET_CATEGORIES:
        if cat not in gt_df.columns or cat not in pred_df.columns:
            continue
        y_true = gt_df[cat].to_numpy(dtype=float)
        y_pred = pred_df[cat].to_numpy(dtype=float)

        mae = float(np.mean(np.abs(y_true - y_pred)))
        sum_true = float(np.sum(y_true))
        sum_pred = float(np.sum(y_pred))
        nee = float(abs(sum_true - sum_pred) / max(sum_true, 1e-6))

        # Standby-aware threshold: prevents always-ON circuits from trivially scoring F1=1.0
        p10 = float(np.percentile(y_true, 10))
        p90 = float(np.percentile(y_true, 90))
        if p10 > on_threshold_w:
            eff_thresh = p10 + 0.30 * max(p90 - p10, 100.0)
        else:
            eff_thresh = on_threshold_w

        true_on = y_true >= eff_thresh
        pred_on = y_pred >= eff_thresh
        tp = float(np.sum(true_on & pred_on))
        fp = float(np.sum(~true_on & pred_on))
        fn = float(np.sum(true_on & ~pred_on))
        precision = float(tp / max(tp + fp, 1e-6)) if (tp + fp) > 0 else 0.0
        recall = float(tp / max(tp + fn, 1e-6)) if (tp + fn) > 0 else 0.0
        f1 = float((2 * precision * recall) / max(precision + recall, 1e-6)) if (precision + recall) > 0 else 0.0

        per_category[cat] = {
            "mae_w": round(mae, 2),
            "normalised_energy_error": round(nee, 4),
            "event_precision": round(precision, 4),
            "event_recall": round(recall, 4),
            "event_f1": round(f1, 4),
            "active_threshold_w": round(eff_thresh, 1),
        }
        total_abs_err += float(np.sum(np.abs(y_true - y_pred)))

    # False-positive predictions on categories absent from ground truth (e.g., water_pump in COMBED)
    false_pos_by_cat: Dict[str, float] = {}
    for cat in TARGET_CATEGORIES:
        if cat not in gt_df.columns and cat in pred_df.columns:
            false_pos_by_cat[cat] = round(float(np.mean(np.clip(pred_df[cat].to_numpy(dtype=float), 0.0, None))), 2)

    total_agg = float(np.sum(aggregate_w))
    explained_sum = float(sum(pred_df[c].sum() for c in TARGET_CATEGORIES if c in pred_df.columns))
    residual_sum = (
        float(pred_df["residual"].sum())
        if "residual" in pred_df.columns
        else max(0.0, total_agg - explained_sum)
    )

    return {
        "per_category": per_category,
        "overall_mae_w": round(total_abs_err / max(len(aggregate_w) * len(per_category), 1), 2),
        "fraction_energy_explained": round(min(1.0, explained_sum / max(total_agg, 1e-6)), 4),
        "residual_fraction": round(max(0.0, residual_sum / max(total_agg, 1e-6)), 4),
        "false_positive_absent_w": round(sum(false_pos_by_cat.values()), 2),
        "false_positive_by_category": false_pos_by_cat,
    }


def evaluate_forecast(y_true: np.ndarray, y_pred: np.ndarray) -> Dict[str, float]:
    y_true = np.asarray(y_true, dtype=float)
    y_pred = np.asarray(y_pred, dtype=float)
    mae = float(np.mean(np.abs(y_true - y_pred)))
    rmse = float(np.sqrt(np.mean((y_true - y_pred) ** 2)))
    wape = float(np.sum(np.abs(y_true - y_pred)) / max(np.sum(np.abs(y_true)), 1e-6) * 100.0)
    return {
        "mae_kwh": round(mae, 3),
        "rmse_kwh": round(rmse, 3),
        "wape_pct": round(wape, 2),
    }
