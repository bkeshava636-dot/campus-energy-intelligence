"""
Real-Time NILM Inference Service.

CRITICAL ISOLATION GUARANTEE:
This module NEVER imports, queries, or accesses ground-truth submeter tables.
Inference receives ONLY aggregate meter readings and outputs category-level
estimates plus explicit unknown/residual energy.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Dict, List

import numpy as np
import pandas as pd

from ml.nilm.models import FhmmNilmModel, Seq2PointNilmModel, ThresholdNilmModel

MODEL_VERSION = "phase2-v2.0"


@dataclass
class InferenceMetadata:
    model_name: str
    model_version: str
    source_type: str
    window_size: int
    input_samples: int
    incomplete_window_padded: bool


def infer_from_aggregate_records(
    agg_records: List[Dict[str, Any]],
    model_name: str = "fhmm",
    source_type: str = "simulated",
    fitted_model: Any | None = None,
) -> tuple[pd.DataFrame, InferenceMetadata]:
    """
    Runs NILM inference strictly from aggregate meter records [{'ts': ..., 'total_power_w': ...}].
    Preserves timestamp ordering and handles short/incomplete windows safely.
    """
    if not agg_records:
        raise ValueError("Cannot run NILM inference on empty aggregate readings.")

    df = pd.DataFrame(agg_records).copy()
    df["ts"] = pd.to_datetime(df["ts"], utc=True)
    df = df.sort_values("ts").drop_duplicates(subset=["ts"], keep="last").reset_index(drop=True)

    agg_w = pd.to_numeric(df["total_power_w"], errors="coerce").fillna(0.0).clip(lower=0.0).to_numpy(dtype=float)

    if fitted_model is not None:
        model = fitted_model
    else:
        model_cls = {"threshold": ThresholdNilmModel, "fhmm": FhmmNilmModel, "seq2point": Seq2PointNilmModel}.get(
            model_name
        )
        if model_cls is None:
            raise ValueError(f"Unsupported NILM model_name: {model_name}")
        model = model_cls()

    window_size = getattr(model, "window_size", 1)
    incomplete_padded = len(agg_w) < window_size

    pred_df = model.predict(agg_w)
    pred_df.insert(0, "ts", df["ts"].to_numpy())
    pred_df["model_version"] = MODEL_VERSION
    pred_df["source_type"] = source_type

    meta = InferenceMetadata(
        model_name=model_name,
        model_version=MODEL_VERSION,
        source_type=source_type,
        window_size=window_size,
        input_samples=len(agg_w),
        incomplete_window_padded=incomplete_padded,
    )
    return pred_df, meta
