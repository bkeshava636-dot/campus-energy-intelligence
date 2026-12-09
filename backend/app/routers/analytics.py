from datetime import date, datetime, time, timezone
import json
from pathlib import Path
from typing import Optional

import numpy as np
import pandas as pd
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.config import settings
from app.db import get_db
from app.models import (
    AggregateMeterReading,
    Appliance,
    Building,
    DemandForecast,
    EvaluationRun,
    GroundTruthSubmeterReading,
    NilmPrediction,
    ScheduleRecommendation,
    TelemetryContext,
    WasteAlert,
)
from app.schemas import AlertActionIn, BuildingOut, NilmPredictionOut, OptimiseRequestIn, WasteAlertOut
from ml.anomaly.detector import detect_waste_alerts
from ml.evaluation.metrics import evaluate_nilm
from ml.forecasting.models import predict_next_day_24h, train_and_evaluate_forecasters
from ml.forecasting.solar_weather import build_solar_tariff_day
from ml.nilm.models import FhmmNilmModel, Seq2PointNilmModel, ThresholdNilmModel
from ml.optimisation.scheduler import optimise_flexible_schedule

router = APIRouter(prefix="/api/v1", tags=["Analytics"])


def _get_building(db: Session, code: str) -> Building:
    b = db.query(Building).filter(Building.code == code).first()
    if not b:
        raise HTTPException(status_code=404, detail=f"Building '{code}' not found")
    return b


@router.get("/buildings", response_model=list[BuildingOut])
def list_buildings(db: Session = Depends(get_db)):
    return db.query(Building).order_by(Building.id).all()


@router.get("/buildings/{code}/overview")
def building_overview(
    code: str,
    source_type: str = Query("simulated"),
    db: Session = Depends(get_db),
):
    b = _get_building(db, code)
    readings = (
        db.query(AggregateMeterReading)
        .filter_by(building_id=b.id, source_type=source_type)
        .order_by(AggregateMeterReading.ts.desc())
        .limit(96)
        .all()
    )
    if not readings:
        return {
            "building": BuildingOut.model_validate(b),
            "source_type": source_type,
            "has_data": False,
            "latest_power_kw": 0.0,
            "daily_kwh": 0.0,
            "solar_kw": 0.0,
            "grid_import_kw": 0.0,
            "series": [],
        }

    latest_kw = round(readings[0].total_power_w / 1000.0, 2)
    daily_kwh = round(sum((r.energy_kwh or (r.total_power_w / 1000.0) * 0.25) for r in readings), 2)
    solar_profile = build_solar_tariff_day(date.today(), settings.campus_latitude, settings.campus_longitude)
    hr = readings[0].ts.hour
    solar_kw = round(solar_profile[hr]["predicted_solar_kw"], 2)
    grid_kw = round(max(0.0, latest_kw - solar_kw), 2)
    return {
        "building": BuildingOut.model_validate(b),
        "source_type": source_type,
        "has_data": True,
        "latest_power_kw": latest_kw,
        "daily_kwh": daily_kwh,
        "solar_kw": solar_kw,
        "grid_import_kw": grid_kw,
        "series": [
            {"ts": r.ts.isoformat(), "total_power_kw": round(r.total_power_w / 1000.0, 3)}
            for r in reversed(readings)
        ],
    }


@router.post("/buildings/{code}/nilm/run")
def run_nilm_inference(
    code: str,
    model_name: str = Query("fhmm", pattern="^(threshold|fhmm|seq2point)$"),
    source_type: str = Query("simulated"),
    db: Session = Depends(get_db),
):
    """Runs NILM inference strictly from aggregate_meter_readings."""
    b = _get_building(db, code)
    agg_rows = (
        db.query(AggregateMeterReading)
        .filter_by(building_id=b.id, source_type=source_type)
        .order_by(AggregateMeterReading.ts.asc())
        .all()
    )
    if not agg_rows:
        raise HTTPException(status_code=400, detail="No aggregate meter readings found for this building.")

    agg_w = np.array([r.total_power_w for r in agg_rows], dtype=float)
    model_cls = {"threshold": ThresholdNilmModel, "fhmm": FhmmNilmModel, "seq2point": Seq2PointNilmModel}[model_name]
    model = model_cls()

    # Optional offline fit if isolated ground truth exists for training
    gt_rows = (
        db.query(GroundTruthSubmeterReading)
        .filter_by(building_id=b.id, source_type=source_type)
        .order_by(GroundTruthSubmeterReading.ts.asc())
        .all()
    )
    if gt_rows:
        gt_df = pd.DataFrame([{"ts": r.ts, "category": r.category, "w": r.actual_power_w} for r in gt_rows])
        gt_pivot = gt_df.pivot_table(index="ts", columns="category", values="w", fill_value=0.0)
        agg_idx = pd.DataFrame({"ts": [r.ts for r in agg_rows], "agg": agg_w}).set_index("ts")
        joined = agg_idx.join(gt_pivot, how="inner")
        if len(joined) >= 20:
            split = int(len(joined) * 0.7)
            model.fit(joined["agg"].to_numpy()[:split], joined.iloc[:split])

    # Inference uses ONLY agg_w
    pred_df = model.predict(agg_w)
    for idx, r in enumerate(agg_rows):
        row = pred_df.iloc[idx]
        existing = (
            db.query(NilmPrediction)
            .filter_by(building_id=b.id, ts=r.ts, model_name=model_name, source_type=source_type)
            .first()
        )
        vals = dict(
            ac_w=float(row["ac"]),
            lighting_w=float(row["lighting"]),
            lab_w=float(row["lab_equipment"]),
            pump_w=float(row["water_pump"]),
            residual_w=float(row["residual"]),
        )
        if existing:
            for k, v in vals.items():
                setattr(existing, k, v)
        else:
            db.add(NilmPrediction(building_id=b.id, ts=r.ts, model_name=model_name, source_type=source_type, **vals))
    db.commit()
    return {"status": "ok", "building_code": code, "model_name": model_name, "count": len(agg_rows)}


@router.get("/buildings/{code}/nilm", response_model=list[NilmPredictionOut])
def get_nilm_predictions(
    code: str,
    model_name: str = Query("fhmm"),
    source_type: str = Query("simulated"),
    limit: int = Query(200, le=2000),
    db: Session = Depends(get_db),
):
    b = _get_building(db, code)
    rows = (
        db.query(NilmPrediction)
        .filter_by(building_id=b.id, model_name=model_name, source_type=source_type)
        .order_by(NilmPrediction.ts.desc())
        .limit(limit)
        .all()
    )
    return list(reversed(rows))


@router.get("/buildings/{code}/validation")
def get_nilm_validation(
    code: str,
    model_name: str = Query("fhmm"),
    source_type: str = Query("simulated"),
    db: Session = Depends(get_db),
):
    b = _get_building(db, code)
    preds = (
        db.query(NilmPrediction)
        .filter_by(building_id=b.id, model_name=model_name, source_type=source_type)
        .order_by(NilmPrediction.ts.asc())
        .all()
    )
    gts = (
        db.query(GroundTruthSubmeterReading)
        .filter_by(building_id=b.id, source_type=source_type)
        .order_by(GroundTruthSubmeterReading.ts.asc())
        .all()
    )
    aggs = (
        db.query(AggregateMeterReading)
        .filter_by(building_id=b.id, source_type=source_type)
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

    metrics = evaluate_nilm(gt_df.loc[common_idx], pred_df.loc[common_idx], agg_df.loc[common_idx, "agg"].to_numpy())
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
        comparison.append(
            {
                "category": cat,
                "actual_avg_w": round(float(gt_df.loc[common_idx, cat].mean()), 1) if cat in gt_df.columns else 0.0,
                "predicted_avg_w": round(float(pred_df.loc[common_idx, cat].mean()), 1),
            }
        )
    return {"has_validation": True, "source_type": source_type, "metrics": metrics, "comparison": comparison}


@router.post("/buildings/{code}/alerts/scan")
def scan_waste_alerts(
    code: str,
    model_name: str = Query("fhmm"),
    source_type: str = Query("simulated"),
    db: Session = Depends(get_db),
):
    b = _get_building(db, code)
    preds = (
        db.query(NilmPrediction)
        .filter_by(building_id=b.id, model_name=model_name, source_type=source_type)
        .order_by(NilmPrediction.ts.asc())
        .all()
    )
    if not preds:
        return {"alerts_created": 0}

    nilm_df = pd.DataFrame(
        [
            {"ts": p.ts, "ac_w": p.ac_w, "lighting_w": p.lighting_w, "lab_w": p.lab_w, "pump_w": p.pump_w}
            for p in preds
        ]
    )
    ctxs = (
        db.query(TelemetryContext)
        .filter_by(building_id=b.id, source_type=source_type)
        .order_by(TelemetryContext.ts.asc())
        .all()
    )
    ctx_df = (
        pd.DataFrame(
            [
                {
                    "ts": c.ts,
                    "occupancy_count": c.occupancy_count,
                    "pir_active": c.pir_active,
                    "water_flow_lpm": c.water_flow_lpm,
                    "water_level_pct": c.water_level_pct,
                }
                for c in ctxs
            ]
        )
        if ctxs
        else None
    )

    found = detect_waste_alerts(nilm_df, open_time=b.open_time, close_time=b.close_time, context_df=ctx_df)
    for item in found:
        db.add(WasteAlert(building_id=b.id, **item))
    db.commit()
    return {"alerts_created": len(found)}


@router.get("/alerts", response_model=list[WasteAlertOut])
def list_alerts(building_code: Optional[str] = None, db: Session = Depends(get_db)):
    q = db.query(WasteAlert)
    if building_code:
        b = _get_building(db, building_code)
        q = q.filter(WasteAlert.building_id == b.id)
    return q.order_by(WasteAlert.detected_at.desc()).limit(100).all()


@router.patch("/alerts/{alert_id}", response_model=WasteAlertOut)
def update_alert_status(alert_id: int, action: AlertActionIn, db: Session = Depends(get_db)):
    alert = db.query(WasteAlert).filter(WasteAlert.id == alert_id).first()
    if not alert:
        raise HTTPException(status_code=404, detail="Alert not found")
    alert.status = action.status
    alert.reviewed_by = action.reviewed_by
    alert.reviewed_at = datetime.now(timezone.utc)
    db.commit()
    db.refresh(alert)
    return alert


@router.get("/buildings/{code}/forecast")
def get_demand_forecast(
    code: str,
    source_type: str = Query("simulated"),
    db: Session = Depends(get_db),
):
    b = _get_building(db, code)
    aggs = (
        db.query(AggregateMeterReading)
        .filter_by(building_id=b.id, source_type=source_type)
        .order_by(AggregateMeterReading.ts.asc())
        .all()
    )
    if len(aggs) < 48:
        return {"has_forecast": False, "message": "Need at least 48 hourly/aggregated samples for forecasting."}

    df = pd.DataFrame([{"ts": a.ts, "kwh": a.total_power_w / 1000.0} for a in aggs])
    df["ts"] = pd.to_datetime(df["ts"])
    hourly = df.set_index("ts").resample("1h").mean().dropna().reset_index()
    if len(hourly) < 48:
        return {"has_forecast": False, "message": "Need at least 48 hourly points after resampling."}

    preds, metrics, test_df = train_and_evaluate_forecasters(hourly, test_hours=min(24, len(hourly) // 3))
    next_day_df = predict_next_day_24h(hourly)

    # Persist next-day LightGBM forecast
    for _, row in next_day_df.iterrows():
        t_date = pd.to_datetime(row["ts"]).date()
        hr = int(row["hour_of_day"])
        existing = (
            db.query(DemandForecast)
            .filter_by(building_id=b.id, target_date=t_date, hour_of_day=hr, model_name="lightgbm")
            .first()
        )
        if existing:
            existing.predicted_kwh = float(row["lightgbm_kwh"])
        else:
            db.add(
                DemandForecast(
                    building_id=b.id,
                    target_date=t_date,
                    hour_of_day=hr,
                    model_name="lightgbm",
                    predicted_kwh=float(row["lightgbm_kwh"]),
                )
            )
    db.commit()

    series = []
    for i in range(len(test_df)):
        series.append(
            {
                "ts": test_df["ts"].iloc[i].isoformat(),
                "actual_kwh": round(float(test_df["kwh"].iloc[i]), 2),
                "seasonal_naive_kwh": round(float(preds["seasonal_naive"][i]), 2),
                "random_forest_kwh": round(float(preds["random_forest"][i]), 2),
                "lightgbm_kwh": round(float(preds["lightgbm"][i]), 2),
            }
        )
    next_day_series = [
        {
            "ts": pd.to_datetime(r["ts"]).isoformat(),
            "hour_of_day": int(r["hour_of_day"]),
            "seasonal_naive_kwh": round(float(r["seasonal_naive_kwh"]), 2),
            "random_forest_kwh": round(float(r["random_forest_kwh"]), 2),
            "lightgbm_kwh": round(float(r["lightgbm_kwh"]), 2),
        }
        for _, r in next_day_df.iterrows()
    ]
    return {
        "has_forecast": True,
        "source_type": source_type,
        "metrics": metrics,
        "series": series,
        "next_day_series": next_day_series,
    }


@router.post("/optimisation/run")
def run_optimisation(req: OptimiseRequestIn, db: Session = Depends(get_db)):
    b = _get_building(db, req.building_code)
    app = (
        db.query(Appliance)
        .filter_by(building_id=b.id, name=req.appliance_name)
        .first()
    )
    if not app:
        raise HTTPException(status_code=404, detail=f"Appliance '{req.appliance_name}' not found in '{req.building_code}'")

    solar_day = build_solar_tariff_day(
        req.target_date, settings.campus_latitude, settings.campus_longitude, peak_dc_kw=req.peak_dc_kw
    )
    solar_kw = (
        req.solar_override_kw
        if (req.solar_override_kw and len(req.solar_override_kw) == 24)
        else [row["predicted_solar_kw"] for row in solar_day]
    )
    tariff_inr = (
        req.tariff_override_inr
        if (req.tariff_override_inr and len(req.tariff_override_inr) == 24)
        else [row["tariff_inr_per_kwh"] for row in solar_day]
    )

    # Prefer persisted LightGBM forecast -> historical hourly mean -> explicit default fallback
    fcst_rows = (
        db.query(DemandForecast)
        .filter_by(building_id=b.id, target_date=req.target_date, model_name="lightgbm")
        .order_by(DemandForecast.hour_of_day.asc())
        .all()
    )
    if len(fcst_rows) == 24:
        base_demand_kw = [r.predicted_kwh for r in fcst_rows]
        base_load_source = "forecast"
    else:
        aggs = (
            db.query(AggregateMeterReading)
            .filter_by(building_id=b.id)
            .order_by(AggregateMeterReading.ts.desc())
            .limit(24 * 7)
            .all()
        )
        if aggs:
            agg_df = pd.DataFrame([{"hr": a.ts.hour, "kw": a.total_power_w / 1000.0} for a in aggs])
            hourly_mean = agg_df.groupby("hr")["kw"].mean().to_dict()
            base_demand_kw = [round(float(hourly_mean.get(h, 4.0)), 2) for h in range(24)]
            base_load_source = "historical_mean"
        else:
            base_demand_kw = [6.0 if 9 <= h <= 18 else 2.5 for h in range(24)]
            base_load_source = "default_fallback"

    result = optimise_flexible_schedule(
        base_demand_kw=base_demand_kw,
        solar_kw=solar_kw,
        tariff_inr=tariff_inr,
        appliance_power_kw=app.rated_power_w / 1000.0,
        required_hours=req.required_hours,
        allowed_start_hour=req.allowed_start_hour,
        allowed_end_hour=req.allowed_end_hour,
        max_capacity_kw=b.max_capacity_kw,
        require_contiguous=req.require_contiguous,
    )

    sh, sm = map(int, result["recommended_start"].split(":"))
    eh, em = map(int, result["recommended_end"].split(":"))
    rec = ScheduleRecommendation(
        building_id=b.id,
        appliance_id=app.id,
        target_date=req.target_date,
        recommended_start=time(sh, sm),
        recommended_end=time(eh, em),
        expected_solar_kw=result["expected_solar_kw"],
        baseline_cost_inr=result["baseline_cost_inr"],
        optimised_cost_inr=result["optimised_cost_inr"],
        expected_savings_inr=result["expected_savings_inr"],
        rationale=result["rationale"],
    )
    db.add(rec)
    db.commit()
    return {
        "recommendation": result,
        "base_load_source": base_load_source,
        "hourly_profile": solar_day,
    }


@router.get("/optimisation/schedules")
def list_schedules(building_code: Optional[str] = None, db: Session = Depends(get_db)):
    q = db.query(ScheduleRecommendation)
    if building_code:
        b = _get_building(db, building_code)
        q = q.filter(ScheduleRecommendation.building_id == b.id)
    return q.order_by(ScheduleRecommendation.id.desc()).limit(50).all()


@router.get("/experiments/results")
def get_experiment_results():
    """Returns saved NILM and forecasting experiment JSON artifacts."""
    results_dir = Path(__file__).resolve().parents[2] / "experiments" / "results"
    if not results_dir.exists():
        return {"experiments": []}
    items = []
    for path in sorted(results_dir.glob("*.json")):
        try:
            items.append(json.loads(path.read_text(encoding="utf-8")))
        except Exception:
            continue
    return {"experiments": items}
