from fastapi.testclient import TestClient

from app.main import app


def test_audit_four_buildings_and_40_appliances():
    with TestClient(app) as client:
        h = client.get("/api/v1/twin/hierarchy").json()
        b_ids = [b["id"] for b in h["buildings"]]
        assert b_ids == ["academic_block", "computer_lab", "library", "hostel"]
        total_apps = sum(len(r["appliances"]) for b in h["buildings"] for f in b["floors"] for r in f["rooms"])
        assert total_apps == 40
        for b in h["buildings"]:
            assert "nilm_estimates_kw" in b
            assert "unknown_residual" in b["nilm_estimates_kw"]


def test_audit_simulator_controls_and_repeated_reset():
    with TestClient(app) as client:
        for action in ("start", "pause", "resume", "step", "reset", "reset"):
            res = client.post("/api/v1/twin/control", json={"action": action, "steps": 2})
            assert res.status_code == 200
        bad = client.post("/api/v1/twin/control", json={"action": "invalid_cmd"})
        assert bad.status_code == 400


def test_audit_edge_cases_and_invalid_inputs():
    with TestClient(app) as client:
        assert client.post("/api/v1/twin/appliances/nonexistent_app/state", json={"enabled": True}).status_code == 404
        assert client.patch("/api/v1/twin/appliances/nonexistent_app/power", json={"rated_power_kw": 2.0}).status_code == 404
        assert client.post("/api/v1/twin/scenarios", json={"scenario_type": "ac_after_hours", "building_id": "missing_bldg"}).status_code == 404
        assert client.post(
            "/api/v1/ingest/aggregate",
            json={"source_type": "simulated", "readings": [{"building_code": "library", "ts": "not-a-timestamp", "total_power_w": 100.0}]},
        ).status_code == 422
        assert client.post(
            "/api/v1/ingest/aggregate",
            json={"source_type": "simulated", "readings": [{"building_code": "library", "ts": "2026-12-10T10:00:00+05:30", "total_power_w": 0.0}]},
        ).status_code == 200
