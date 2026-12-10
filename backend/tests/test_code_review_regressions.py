from datetime import date, datetime, timedelta, timezone
from pathlib import Path
import sqlite3

from fastapi.testclient import TestClient
import pandas as pd

from app.db import engine
from app.main import app
from app.twin_bridge import estimate_categories_from_aggregate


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


def test_pytest_does_not_touch_live_demo_db():
    db_str = str(engine.url)
    assert "test_campus_energy.db" in db_str
    assert not db_str.endswith("/campus_energy.db")


def test_sqlite_backup_and_recovery(tmp_path: Path):
    with TestClient(app) as client:
        assert client.get("/health").status_code == 200
    assert engine.url.database is not None
    src_path = Path(engine.url.database)
    backup_path = tmp_path / "backup.db"
    with sqlite3.connect(src_path) as src_conn, sqlite3.connect(backup_path) as dst_conn:
        src_conn.backup(dst_conn)
    with sqlite3.connect(backup_path) as check_conn:
        count = check_conn.execute("SELECT COUNT(*) FROM buildings").fetchone()[0]
    assert count == 4


def test_duplicate_aggregate_ingestion_is_idempotent():
    with TestClient(app) as client:
        ts = "2026-12-10T15:00:00+05:30"
        assert client.post(
            "/api/v1/ingest/aggregate",
            json={"source_type": "simulated", "readings": [{"building_code": "computer_lab", "ts": ts, "total_power_w": 4000.0}]},
        ).status_code == 200
        res2 = client.post(
            "/api/v1/ingest/aggregate",
            json={"source_type": "simulated", "readings": [{"building_code": "computer_lab", "ts": ts, "total_power_w": 4500.0}]},
        )
        assert res2.status_code == 200
        assert res2.json()["inserted"] == 0


def test_simulator_reset_clears_active_scenarios():
    with TestClient(app) as client:
        client.post(
            "/api/v1/twin/scenarios",
            json={"scenario_type": "ac_after_hours", "building_id": "academic_block", "affected_appliance_id": "ab_ac_1"},
        )
        res = client.post("/api/v1/twin/control", json={"action": "reset"})
        assert res.status_code == 200
        assert len(res.json()["alerts"]) == 0


def test_twin_update_appliance_power():
    with TestClient(app) as client:
        h = client.get("/api/v1/twin/hierarchy").json()
        first_b = h["buildings"][0]
        first_app_id = first_b["floors"][0]["rooms"][0]["appliances"][0]["id"]

        r_bad = client.patch(f"/api/v1/twin/appliances/{first_app_id}/power", json={"rated_power_kw": -1.0})
        assert r_bad.status_code == 422

        r_ok = client.patch(f"/api/v1/twin/appliances/{first_app_id}/power", json={"rated_power_kw": 2.75})
        assert r_ok.status_code == 200
        b_after = next(b for b in r_ok.json()["buildings"] if b["id"] == first_b["id"])
        apps = [a for f in b_after["floors"] for r in f["rooms"] for a in r["appliances"]]
        updated_app = next(a for a in apps if a["id"] == first_app_id)
        assert updated_app["rated_power_kw"] == 2.75
