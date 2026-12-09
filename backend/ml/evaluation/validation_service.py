"""
Isolated Ground-Truth Validation Service.
Compares separately stored simulator/submeter ground-truth readings against
stored NILM predictions without ever feeding ground truth into inference.
"""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Dict

import pandas as pd
from sqlalchemy.orm import Session

from app.models import (
    AggregateMeterReading,
    EvaluationRun,
    GroundTruthSubmeterReading,
    NilmPrediction,
)
from ml.evaluation.metrics import evaluate_nilm


def evaluate_building_nilm(
    db: Session,
    building_id: int,
    model_name: str,
    source_type: str,
) -> Dict[str, Any]:
    preds = (
        db.query(NilmPrediction)
        .filter_by(building_id=building_id, model_name=model_name, source_type=source_type)
        .order_by(NilmPrediction.ts.asc())
        .all()
    )
    gts = (
        db.query(GroundTruthSubmeterReading)
        .filter_by(building_id=building_id, source_type=source_type)
        .order_by(GroundTruthSubmeterReading.ts.asc())
        .all()
    )
    aggs = (
        db.query(AggregateMeterReading)
        .filter_by(building_id=building_id, source_type=source_type)
        .order_by(AggregateMeterReading.ts.asc())
        .all()
    )
    if not preds or not gts or not aggs:
        return {"has_validation": False, "source_type": source_type, "metrics": None, "comparison": []}

    pred_df = pd.DataFrame(
        [
            {
                "ts": p.ts,
                "ac": p.ac_w,
                "lighting": p.lighting_w,
                "lab_equipment": p.lab_w,
                "water_pump": p.pump_w,
                "residual": p.residual_w,
            }
            for p in preds
        ]
    ).set_index("ts")
    gt_df = (
        pd.DataFrame([{"ts": g.ts, "category": g.category, "w": g.actual_power_w} for g in gts])
        .pivot_table(index="ts", columns="category", values="w", fill_value=0.0)
    )
    agg_df = pd.DataFrame([{"ts": a.ts, "agg": a.total_power_w} for a in aggs]).set_index("ts")

    common_idx = pred_df.index.intersection(gt_df.index).intersection(agg_df.index)
    if len(common_idx) == 0:
        return {"has_validation": False, "source_type": source_type, "metrics": None, "comparison": []}

    metrics = evaluate_nilm(
        gt_df.loc[common_idx],
        pred_df.loc[common_idx],
        agg_df.loc[common_idx, "agg"].to_numpy(),
    )
    db.add(
        EvaluationRun(
            run_at=datetime.now(timezone.utc),
            module="nilm",
            model_name=model_name,
            source_type=source_type,
            split_info=f"{len(common_idx)} aligned samples",
            metrics=metrics,
        )
    )
    db.commit()

    comparison = []
    for cat in ["ac", "lighting", "lab_equipment", "water_pump"]:
        if cat in gt_df.columns:
            comparison.append(
                {
                    "category": cat,
                    "actual_avg_w": round(float(gt_df.loc[common_idx, cat].mean()), 1),
                    "predicted_avg_w": round(float(pred_df.loc[common_idx, cat].mean()), 1),
                }
            )
    return {"has_validation": True, "source_type": source_type, "metrics": metrics, "comparison": comparison}
