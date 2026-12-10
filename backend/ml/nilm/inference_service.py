"""
Real-Time NILM Inference Service.

CRITICAL ISOLATION GUARANTEE:
This module NEVER imports, queries, or accesses ground-truth submeter tables.
Inference receives ONLY aggregate meter readings and outputs category-level
estimates plus explicit unknown/residual energy.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
import threading
from typing import Any, Dict, List

import pandas as pd

from ml.nilm.models import FhmmNilmModel, Seq2PointNilmModel, ThresholdNilmModel

MODEL_VERSION = "phase2-v2.0"
COMBED_SEQ2POINT_CKPT = Path(__file__).resolve().parents[1] / "checkpoints" / "seq2point_combed_academic_block.pt"

_ckpt_lock = threading.Lock()
_cached_seq2point: Seq2PointNilmModel | None = None


@dataclass
class InferenceMetadata:
    model_name: str
    model_version: str
    checkpoint_version: str
    source_type: str
    window_size: int
    input_samples: int
    incomplete_window_padded: bool
    training_dataset: str
    checkpoint_status: str
    active_categories: List[str]


def load_combed_seq2point_model() -> Seq2PointNilmModel:
    """Load and cache the verified COMBED Seq2Point checkpoint (never returns random weights)."""
    global _cached_seq2point
    with _ckpt_lock:
        if _cached_seq2point is None:
            _cached_seq2point = Seq2PointNilmModel.load_checkpoint(COMBED_SEQ2POINT_CKPT)
        return _cached_seq2point


def clear_cached_seq2point_model() -> None:
    global _cached_seq2point
    with _ckpt_lock:
        _cached_seq2point = None


def get_preferred_model_name(source_type: str) -> str:
    """Prefer trained Seq2Point for COMBED when its verified checkpoint is available."""
    if source_type == "combed" and COMBED_SEQ2POINT_CKPT.exists():
        return "seq2point"
    return "fhmm"


def get_nilm_deployment_status() -> Dict[str, Any]:
    ckpt_exists = COMBED_SEQ2POINT_CKPT.exists()
    ckpt_valid = False
    model_version = None
    training_dataset = None
    window_size = 19
    active_categories: List[str] = []
    err_msg = None

    if ckpt_exists:
        try:
            m = load_combed_seq2point_model()
            ckpt_valid = bool(m.is_trained)
            model_version = m.model_version
            training_dataset = m.training_dataset
            window_size = m.window_size
            active_categories = list(m.active_categories)
        except Exception as exc:
            err_msg = str(exc)

    return {
        "preferred_models": {
            "combed": "seq2point" if ckpt_valid else "fhmm",
            "simulated": "fhmm",
            "real_hybrid": "fhmm",
        },
        "seq2point_checkpoint": {
            "exists": ckpt_exists,
            "valid": ckpt_valid,
            "path": str(COMBED_SEQ2POINT_CKPT.name),
            "model_version": model_version,
            "training_dataset": training_dataset,
            "window_size": window_size,
            "active_categories": active_categories,
            "masked_categories": ["water_pump"],
            "error": err_msg,
        },
    }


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
        ckpt_status = "calibrated_in_memory"
        train_ds = getattr(model, "training_dataset", None) or "Building Appliance Configuration"
    elif model_name == "seq2point":
        model = load_combed_seq2point_model()
        ckpt_status = "loaded_verified_checkpoint"
        train_ds = getattr(model, "training_dataset", None) or "COMBED (IIIT Delhi - Academic Block)"
    elif model_name == "fhmm":
        model = FhmmNilmModel()
        ckpt_status = "default_fhmm_states"
        train_ds = "Default FHMM Priors"
    elif model_name == "threshold":
        model = ThresholdNilmModel()
        ckpt_status = "default_threshold_rules"
        train_ds = "Default Threshold Rules"
    else:
        raise ValueError(f"Unsupported NILM model_name: {model_name}")

    window_size = getattr(model, "window_size", 1)
    incomplete_padded = len(agg_w) < window_size
    ckpt_version = str(getattr(model, "model_version", None) or MODEL_VERSION)
    active_cats = list(getattr(model, "active_categories", ["ac", "lighting", "lab_equipment", "water_pump"]))

    pred_df = model.predict(agg_w)
    pred_df.insert(0, "ts", df["ts"].to_numpy())
    pred_df["model_version"] = MODEL_VERSION
    pred_df["source_type"] = source_type

    meta = InferenceMetadata(
        model_name=model_name,
        model_version=MODEL_VERSION,
        checkpoint_version=ckpt_version,
        source_type=source_type,
        window_size=window_size,
        input_samples=len(agg_w),
        incomplete_window_padded=incomplete_padded,
        training_dataset=train_ds,
        checkpoint_status=ckpt_status,
        active_categories=active_cats,
    )
    return pred_df, meta
