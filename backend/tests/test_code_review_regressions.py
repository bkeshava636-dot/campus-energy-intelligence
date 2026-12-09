from datetime import date, datetime, timedelta, timezone

from fastapi.testclient import TestClient

from app.main import app
from app.twin_bridge import estimate_categories_from_aggregate
import pandas as pd


def test_alert_scan_deduplicates_repeated_scans():
    with TestClient(app) as client:
        t0 = datetime(2026, 12, 10, 21, 0, tzinfo=timezone(timedelta(hours=5, minutes=30)))
        agg = [
            {"building_code": "library", "ts": (t0 + timedelta(minutes=15 * i)).isoformat(), "total_power_w": 3800.0}
            for i in range(6)
        ]
        assert client.post("/api/v1/ingest/aggregate", json={"source_type": "simulated", "readings": agg}).status_code == 200
        assert client.post("/api/v1/buildings/library/nilm/run?model_name=fhmm").status_code == 200

        scan1 = client.post("/api/v1/buildings/library/alerts/scan?model_name=fhmm").json()
        scan2 = client.post("/api/v1/buildings/library/alerts/scan?model_name=fhmm").json()
        assert scan1["alerts_detected"] >= 1
        assert scan2["alerts_created"] == 0


def test_optimisation_invalid_window_returns_422_not_500():
    with TestClient(app) as client:
        r1 = client.post(
            "/api/v1/optimisation/run",
            json={
                "building_code": "hostel",
                "target_date": date.today().isoformat(),
                "required_hours": 5,
                "allowed_start_hour": 10,
                "allowed_end_hour": 12,
            },
        )
        assert r1.status_code == 422

        r2 = client.post(
            "/api/v1/optimisation/run",
            json={
                "building_code": "hostel",
                "target_date": date.today().isoformat(),
                "required_hours": 2,
                "tariff_override_inr": [8.0, 10.0],
            },
        )
        assert r2.status_code == 422


def test_twin_bridge_masks_absent_water_pump_for_academic_block():
    ts = pd.Timestamp("2026-01-05 14:00:00")
    est = estimate_categories_from_aggregate("academic_block", 12.0, ts)
    assert est["water_pump"] == 0.0
    assert est["unknown_residual"] >= 0.0


def test_twin_control_step_and_sync_works():
    with TestClient(app) as client:
        res = client.post("/api/v1/twin/control", json={"action": "step", "steps": 2})
        assert res.status_code == 200
        data = res.json()
        assert len(data["buildings"]) == 4
