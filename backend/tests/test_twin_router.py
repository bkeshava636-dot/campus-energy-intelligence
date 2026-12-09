"""Integration tests for the 3D Digital Campus Twin router & Digital Campus Simulator."""

from __future__ import annotations

from pathlib import Path
import sys

BACKEND_ROOT = Path(__file__).resolve().parents[1]
if str(BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(BACKEND_ROOT))

from fastapi import FastAPI
from fastapi.testclient import TestClient
from app.routers import twin

app = FastAPI()
app.include_router(twin.router)
client = TestClient(app)


def test_twin_hierarchy_and_four_buildings():
    res = client.get("/api/v1/twin/hierarchy")
    assert res.status_code == 200
    data = res.json()
    assert {b["id"] for b in data["buildings"]} == {
        "academic_block",
        "computer_lab",
        "library",
        "hostel",
    }


def test_twin_appliance_toggle_updates_simulator():
    off_res = client.post("/api/v1/twin/appliances/acad_ac_1/state", json={"enabled": False})
    assert off_res.status_code == 200
    acad = next(b for b in off_res.json()["buildings"] if b["id"] == "academic_block")
    c1 = next(r for r in acad["floors"][0]["rooms"] if r["id"] == "acad_classroom_1")
    ac = next(a for a in c1["appliances"] if a["id"] == "acad_ac_1")
    assert ac["operating_state"] == "OFF"
    assert ac["actual_power_kw"] == 0.0

    on_res = client.post("/api/v1/twin/appliances/acad_ac_1/state", json={"enabled": True})
    assert on_res.status_code == 200
    acad2 = next(b for b in on_res.json()["buildings"] if b["id"] == "academic_block")
    c1_2 = next(r for r in acad2["floors"][0]["rooms"] if r["id"] == "acad_classroom_1")
    ac2 = next(a for a in c1_2["appliances"] if a["id"] == "acad_ac_1")
    assert ac2["operating_state"] == "ON"
    assert ac2["actual_power_kw"] > 0.5

    client.delete("/api/v1/twin/scenarios")


def test_twin_waste_scenario_alert():
    res = client.post(
        "/api/v1/twin/scenarios",
        json={
            "scenario_type": "ac_after_hours",
            "building_id": "academic_block",
            "affected_appliance_id": "acad_ac_1",
            "duration_minutes": 60,
        },
    )
    assert res.status_code == 200
    assert any(a["appliance_id"] == "acad_ac_1" for a in res.json()["alerts"])
    client.delete("/api/v1/twin/scenarios")
