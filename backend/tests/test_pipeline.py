from datetime import date, datetime, time, timedelta, timezone

import numpy as np
import pandas as pd
from fastapi.testclient import TestClient

from app.main import app
from ml.anomaly.detector import detect_waste_alerts
from ml.evaluation.metrics import evaluate_nilm
from ml.forecasting.models import train_and_evaluate_forecasters
from ml.nilm.models import FhmmNilmModel, Seq2PointNilmModel, ThresholdNilmModel
from ml.optimisation.scheduler import optimise_flexible_schedule


def test_nilm_models_and_residual():
    rng = np.random.default_rng(42)
    n = 60
    ac = np.where(np.arange(n) % 4 < 2, 1500.0, 0.0)
    lighting = np.full(n, 800.0)
    lab = np.where(np.arange(n) % 6 < 3, 2000.0, 0.0)
    pump = np.where(np.arange(n) % 10 < 2, 1000.0, 0.0)
    residual = rng.uniform(150.0, 300.0, size=n)
    agg = ac + lighting + lab + pump + residual

    gt_df = pd.DataFrame(
        {"ac": ac, "lighting": lighting, "lab_equipment": lab, "water_pump": pump}
    )

    for model in (ThresholdNilmModel(), FhmmNilmModel(), Seq2PointNilmModel(epochs=5)):
        model.fit(agg[:40], gt_df.iloc[:40])
        preds = model.predict(agg[40:])
        assert set(["ac", "lighting", "lab_equipment", "water_pump", "residual"]).issubset(preds.columns)
        assert (preds["residual"] >= 0.0).all()
        metrics = evaluate_nilm(gt_df.iloc[40:].reset_index(drop=True), preds.reset_index(drop=True), agg[40:])
        assert 0.0 <= metrics["fraction_energy_explained"] <= 1.0


def test_waste_detection_wording_guardrails():
    ts = pd.date_range("2026-12-09 20:00:00+05:30", periods=6, freq="15min")
    nilm_df = pd.DataFrame(
        {
            "ts": ts,
            "ac_w": [2500.0] * 6,
            "lighting_w": [800.0] * 6,
            "lab_w": [0.0] * 6,
            "pump_w": [1000.0] * 6,
        }
    )

    # Without telemetry: must NOT claim empty room or confirmed dry-running
    alerts_no_ctx = detect_waste_alerts(nilm_df, open_time=time(9, 0), close_time=time(18, 0), expected_pump_max_mins=30.0)
    titles = [a["issue_title"].lower() for a in alerts_no_ctx]
    assert any("possible ac operation" in t for t in titles)
    assert not any("unoccupied" in t for t in titles)
    assert not any("dry-running" in t for t in titles)

    # With occupancy=0 and flow=0 telemetry: stronger evidence-backed wording is allowed
    ctx_df = pd.DataFrame(
        {
            "ts": ts,
            "occupancy_count": [0] * 6,
            "pir_active": [False] * 6,
            "water_flow_lpm": [0.0] * 6,
            "water_level_pct": [20.0] * 6,
        }
    )
    alerts_with_ctx = detect_waste_alerts(
        nilm_df, open_time=time(9, 0), close_time=time(18, 0), context_df=ctx_df, expected_pump_max_mins=30.0
    )
    ctx_titles = [a["issue_title"].lower() for a in alerts_with_ctx]
    assert any("unoccupied" in t for t in ctx_titles)
    assert any("zero-flow" in t for t in ctx_titles)


def test_forecasting_and_ortools_optimisation():
    ts = pd.date_range("2026-11-01 00:00:00+05:30", periods=24 * 10, freq="1h")
    kwh = 5.0 + 4.0 * np.sin((ts.hour - 6) / 24.0 * 2 * np.pi) ** 2
    df = pd.DataFrame({"ts": ts, "kwh": kwh})
    preds, metrics, _ = train_and_evaluate_forecasters(df, test_hours=24)
    assert "lightgbm" in metrics and metrics["lightgbm"]["mae_kwh"] >= 0.0

    solar_kw = [0.0] * 6 + [1.0, 3.0, 6.0, 9.0, 11.0, 12.0, 12.0, 11.0, 8.0, 5.0, 2.0, 0.5] + [0.0] * 6
    tariff = [8.0] * 18 + [12.0] * 5 + [8.0]
    base = [6.0 if 9 <= h <= 18 else 2.5 for h in range(24)]
    res = optimise_flexible_schedule(base, solar_kw, tariff, appliance_power_kw=1.0, required_hours=2)
    assert len(res["chosen_hours"]) == 2
    assert all(10 <= h <= 14 for h in res["chosen_hours"])


def test_api_end_to_end():
    with TestClient(app) as client:
        assert client.get("/health").status_code == 200
        buildings = client.get("/api/v1/buildings").json()
        assert len(buildings) == 4

        t0 = datetime(2026, 12, 9, 10, 0, tzinfo=timezone(timedelta(hours=5, minutes=30)))
        agg_readings = []
        gt_readings = []
        for i in range(25):
            ts = (t0 + timedelta(minutes=15 * i)).isoformat()
            agg_readings.append({"building_code": "computer_lab", "ts": ts, "total_power_w": 6300.0})
            for cat, w in [("ac", 3000.0), ("lighting", 800.0), ("water_pump", 1000.0), ("lab_equipment", 1500.0)]:
                gt_readings.append({"building_code": "computer_lab", "ts": ts, "category": cat, "actual_power_w": w})

        assert client.post("/api/v1/ingest/aggregate", json={"source_type": "simulated", "readings": agg_readings}).status_code == 200
        assert client.post("/api/v1/ingest/ground-truth", json={"source_type": "simulated", "readings": gt_readings}).status_code == 200
        assert client.post("/api/v1/buildings/computer_lab/nilm/run?model_name=fhmm").status_code == 200

        val = client.get("/api/v1/buildings/computer_lab/validation?model_name=fhmm").json()
        assert val["has_validation"] is True

        opt = client.post(
            "/api/v1/optimisation/run",
            json={"building_code": "computer_lab", "target_date": date.today().isoformat(), "required_hours": 2},
        )
        assert opt.status_code == 200
