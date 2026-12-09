"""
NILM Data Validation, Timestamp Alignment, Preprocessing, and Chronological Splitting.
"""

from __future__ import annotations

from typing import Dict, List, Optional, Tuple

import numpy as np
import pandas as pd


def validate_power_dataframe(
    df: pd.DataFrame,
    ts_col: str = "ts",
    power_cols: Optional[List[str]] = None,
) -> Tuple[pd.DataFrame, Dict[str, object]]:
    """
    Validates timestamps, NaNs, negative power values, and duplicate rows.
    Returns cleaned DataFrame and a validation report dict.
    """
    if ts_col not in df.columns:
        raise ValueError(f"Missing timestamp column '{ts_col}'")

    cleaned = df.copy()
    cleaned[ts_col] = pd.to_datetime(cleaned[ts_col], utc=True, errors="coerce")
    invalid_ts = int(cleaned[ts_col].isna().sum())
    cleaned = cleaned.dropna(subset=[ts_col]).sort_values(ts_col)

    dups = int(cleaned.duplicated(subset=[ts_col]).sum())
    if dups > 0:
        cleaned = cleaned.drop_duplicates(subset=[ts_col], keep="last")

    cols = power_cols or [c for c in cleaned.columns if c != ts_col]
    neg_counts: Dict[str, int] = {}
    nan_counts: Dict[str, int] = {}
    for col in cols:
        if col not in cleaned.columns:
            continue
        cleaned[col] = pd.to_numeric(cleaned[col], errors="coerce")
        nan_counts[col] = int(cleaned[col].isna().sum())
        neg_mask = cleaned[col] < 0
        neg_counts[col] = int(neg_mask.sum())
        if neg_counts[col] > 0:
            cleaned.loc[neg_mask, col] = 0.0

    median_step_s = None
    if len(cleaned) >= 2:
        diffs = cleaned[ts_col].diff().dropna().dt.total_seconds()
        median_step_s = round(float(diffs.median()), 2)

    report = {
        "rows_in": int(len(df)),
        "rows_out": int(len(cleaned)),
        "invalid_timestamps_dropped": invalid_ts,
        "duplicate_timestamps_dropped": dups,
        "nan_counts": nan_counts,
        "negative_values_clamped": neg_counts,
        "median_sampling_seconds": median_step_s,
    }
    return cleaned.reset_index(drop=True), report


def align_and_resample(
    agg_df: pd.DataFrame,
    gt_df: Optional[pd.DataFrame] = None,
    ts_col: str = "ts",
    freq: str = "10s",
    ffill_limit: int = 3,
) -> Tuple[pd.DataFrame, Optional[pd.DataFrame]]:
    """
    Resamples aggregate readings (and optionally ground truth) to a uniform grid.
    Ground truth is never merged into aggregate features.
    """
    agg_clean = agg_df.copy()
    agg_clean[ts_col] = pd.to_datetime(agg_clean[ts_col], utc=True)
    agg_res = (
        agg_clean.set_index(ts_col)
        .resample(freq)
        .mean()
        .ffill(limit=ffill_limit)
        .dropna()
    )

    if gt_df is None or gt_df.empty:
        return agg_res.reset_index(), None

    gt_clean = gt_df.copy()
    gt_clean[ts_col] = pd.to_datetime(gt_clean[ts_col], utc=True)
    gt_res = (
        gt_clean.set_index(ts_col)
        .resample(freq)
        .mean()
        .ffill(limit=ffill_limit)
        .dropna()
    )
    common_idx = agg_res.index.intersection(gt_res.index)
    return agg_res.loc[common_idx].reset_index(), gt_res.loc[common_idx].reset_index()


def chronological_split(
    df: pd.DataFrame,
    train_ratio: float = 0.7,
) -> Tuple[pd.DataFrame, pd.DataFrame]:
    if not 0.1 <= train_ratio <= 0.95:
        raise ValueError("train_ratio must be between 0.1 and 0.95")
    split_idx = max(1, int(len(df) * train_ratio))
    return df.iloc[:split_idx].reset_index(drop=True), df.iloc[split_idx:].reset_index(drop=True)
