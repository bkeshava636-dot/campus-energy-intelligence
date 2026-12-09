from datetime import date, datetime, time, timedelta, timezone
from pathlib import Path

import numpy as np
import pandas as pd
import pytest
from fastapi.testclient import TestClient

from app.db import Base
from app.main import app
from ml.anomaly.detector import detect_waste_alerts
from ml.forecasting.models import predict_next_day_24h, train_and_evaluate_forecasters
from ml.nilm.combed_adapter import map_combed_channel
from ml.nilm.preprocessing import align_and_resample, chronological_split, validate_power_dataframe
from ml.optimisation.scheduler import optimise_flexible_schedule


def test_database_schema_consistency():
    schema_sql = (Path(__file__).resolve().parents[2] / "db" / "schema.sql").read_text(encoding="utf-8")
    expected_tables = {
        "buildings",
        "appliances",
        "aggregate_meter_readings",
        "ground_truth_submeter_readings",
        "telemetry_context",
        "timetables_and_holidays",
        "nilm_predictions",
        "waste_alerts",
        "solar_tariff_profiles",
        "demand_forecasts",
        "schedule_recommendations",
        "evaluation_runs",
    }
    assert expected_tables.issubset(set(Base.metadata.tables.keys()))
    for tbl in expected_tables:
        assert f"CREATE TABLE IF NOT EXISTS {tbl}" in schema_sql
    for col in ("alert_type", "severity", "confidence", "time_range_start", "time_range_end"):
        assert col in Base.metadata.tables["waste_alerts"].columns


def test_nilm_preprocessing_and_combed_mapping():
    ts = pd.date_range("2026-12-09 10:00:00+05:30", periods=10, freq="10s")
    df = pd.DataFrame({"ts": ts, "total_power_w": [1000, -50, 1200, np.nan, 1100, 1150, 1300, 1250, 1400, 1350]})
    cleaned, report = validate_power_dataframe(df, ts_col="ts", power_cols=["total_power_w"])
    assert report["negative_values_clamped"]["total_power_w"] == 1
    assert report["nan_counts"]["total_power_w"] == 1
    assert (cleaned["total_power_w"].dropna() >= 0).all()

    agg_res, _ = align_and_resample(cleaned, freq="10s")
    assert (agg_res["total_power_w"] >= 0).all()
    train_df, test_df = chronological_split(agg_res, train_ratio=0.7)
    assert len(train_df) + len(test_df) == len(agg_res)

    assert map_combed_channel("AHU_2_Main") == "ac"
    assert map_combed_channel("Floor3_Lighting") == "lighting"
    assert map_combed_channel("Unknown_Elevator") is None


def test_all_five_anomaly_detectors():
    # Night + daytime + spike + extended pump
    ts = pd.date_range("2026-12-09 01:00:00+05:30", periods=20, freq="15min")
    ac = [2200.0] * 4 + [0.0] * 16
    lighting = [700.0] * 4 + [0.0] * 16
    lab = [0.0] * 18 + [6000.0, 6200.0]
    pump = [1000.0] * 10 + [0.0] * 10
    nilm_df = pd.DataFrame({"ts": ts, "ac_w": ac, "lighting_w": lighting, "lab_w": lab, "pump_w": pump, "residual_w": [100.0] * 20})

    alerts = detect_waste_alerts(nilm_df, open_time=time(9, 0), close_time=time(18, 0), expected_pump_max_mins=60.0)
    alert_types = {a["alert_type"] for a in alerts}
    assert {"after_hours_ac", "after_hours_lighting", "abnormal_pump_runtime", "unexpected_night_baseload", "sudden_consumption_spike"}.issubset(alert_types)
    for a in alerts:
        assert a["severity"] in {"low", "medium", "high"}
        assert a["confidence"] in {"low", "medium", "high"}
        assert a["time_range_start"] is not None and a["time_range_end"] is not None


def test_forecast_rmse_and_next_day():
    ts = pd.date_range("2026-11-01 00:00:00+05:30", periods=24 * 8, freq="1h")
    kwh = 4.0 + 3.0 * np.sin((ts.hour - 6) / 24.0 * 2 * np.pi) ** 2
    df = pd.DataFrame({"ts": ts, "kwh": kwh})
    _, metrics, _ = train_and_evaluate_forecasters(df, test_hours=24)
    assert "rmse_kwh" in metrics["lightgbm"]
    next_day = predict_next_day_24h(df)
    assert len(next_day) == 24
    assert (next_day["lightgbm_kwh"] >= 0.0).all()


def test_ortools_contiguous_and_infeasible_window():
    solar_kw = [0.0] * 6 + [1.0, 3.0, 6.0, 9.0, 11.0, 12.0, 12.0, 11.0, 8.0, 5.0, 2.0, 0.5] + [0.0] * 6
    tariff = [8.0] * 18 + [12.0] * 5 + [8.0]
    base = [6.0 if 9 <= h <= 18 else 2.5 for h in range(24)]
    res = optimise_flexible_schedule(base, solar_kw, tariff, appliance_power_kw=1.0, required_hours=2, require_contiguous=True)
    assert res["chosen_hours"][1] - res["chosen_hours"][0] == 1

    with pytest.raises(ValueError):
        optimise_flexible_schedule(base, solar_kw, tariff, appliance_power_kw=1.0, required_hours=5, allowed_start_hour=10, allowed_end_hour=12)


def test_full_api_integration():
    with TestClient(app) as client:
        t0 = datetime(2026, 12, 7, 0, 0, tzinfo=timezone(timedelta(hours=5, minutes=30)))
        agg_readings = []
        gt_readings = []
        ctx_readings = []
        for h in range(60):
            ts = (t0 + timedelta(hours=h)).isoformat()
            is_night = (h % 24) in (1, 2, 3)
            ac_w = 2500.0 if is_night or (9 <= h % 24 <= 17) else 0.0
            light_w = 800.0 if (9 <= h % 24 <= 17) else 0.0
            pump_w = 1000.0 if (h % 24) in (11, 12) else 0.0
            lab_w = 1500.0 if (10 <= h % 24 <= 16) else 0.0
            total_w = ac_w + light_w + pump_w + lab_w + 200.0
            agg_readings.append({"building_code": "academic_block", "ts": ts, "total_power_w": total_w})
            for cat, w in [("ac", ac_w), ("lighting", light_w), ("water_pump", pump_w), ("lab_equipment", lab_w)]:
                gt_readings.append({"building_code": "academic_block", "ts": ts, "category": cat, "actual_power_w": w})
            ctx_readings.append({"building_code": "academic_block", "ts": ts, "occupancy_count": 0 if is_night else 25, "pir_active": not is_night, "ambient_temp_c": 27.0})

        assert client.post("/api/v1/ingest/aggregate", json={"source_type": "simulated", "readings": agg_readings}).status_code == 200
        assert client.post("/api/v1/ingest/ground-truth", json={"source_type": "simulated", "readings": gt_readings}).status_code == 200
        assert client.post("/api/v1/ingest/context", json={"source_type": "simulated", "readings": ctx_readings}).status_code == 200

        assert client.post("/api/v1/buildings/academic_block/nilm/run?model_name=fhmm").status_code == 200
        assert len(client.get("/api/v1/buildings/academic_block/nilm?model_name=fhmm").json()) > 0
        assert client.get("/api/v1/buildings/academic_block/validation?model_name=fhmm").json()["has_validation"] is True

        scan = client.post("/api/v1/buildings/academic_block/alerts/scan?model_name=fhmm")
        assert scan.status_code == 200
        alerts = client.get("/api/v1/alerts?building_code=academic_block").json()
        assert len(alerts) > 0
        patch = client.patch(f"/api/v1/alerts/{alerts[0]['id']}", json={"status": "confirmed", "reviewed_by": "qa_tester"})
        assert patch.status_code == 200 and patch.json()["status"] == "confirmed"

        fc = client.get("/api/v1/buildings/academic_block/forecast").json()
        assert fc["has_forecast"] is True and len(fc["next_day_series"]) == 24

        opt = client.post(
            "/api/v1/optimisation/run",
            json={"building_code": "academic_block", "target_date": date.today().isoformat(), "required_hours": 2},
        )
        assert opt.status_code == 200
        assert len(client.get("/api/v1/optimisation/schedules?building_code=academic_block").json()) > 0

        exp = client.get("/api/v1/experiments/results")
        assert exp.status_code == 200
        assert len(exp.json()["experiments"]) >= 2
