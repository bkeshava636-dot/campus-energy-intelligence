"""Tests for URJASETU COMBED metadata, Classroom Timetable engine, and Live Demo API."""

from __future__ import annotations

from datetime import date, datetime, time, timezone
import json
from pathlib import Path
from zoneinfo import ZoneInfo

from fastapi.testclient import TestClient

from app.db import Base, SessionLocal, engine
from app.main import app
from app.models import TimetableWasteAlert
from app.seed import seed_defaults

IST = ZoneInfo("Asia/Kolkata")
RESULTS_DIR = Path(__file__).resolve().parents[1] / "experiments" / "results"


def _ensure_seeded():
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    try:
        seed_defaults(db)
    finally:
        db.close()


def test_combed_benchmark_metadata_integrity():
    combed_path = RESULTS_DIR / "nilm_combed_academic_block.json"
    assert combed_path.exists()
    data = json.loads(combed_path.read_text(encoding="utf-8"))

    train_samples = data["train_range"]["samples"]
    test_samples = data["test_range"]["samples"]
    assert train_samples == 58133
    assert test_samples == 24915
    assert train_samples + test_samples == 83048
    assert data["sampling_interval"] == "30s"

    # Duration at 30s sampling: samples * 30 / 3600 hours
    train_hours = round(train_samples * 30 / 3600, 1)
    test_hours = round(test_samples * 30 / 3600, 1)
    assert train_hours == 484.4
    assert test_hours == 207.6

    assert "water_pump" in data["missing_categories"]
    assert data["models"]["threshold"]["overall_mae_w"] == 1315.12
    assert data["models"]["fhmm"]["overall_mae_w"] == 1113.55
    assert data["models"]["seq2point"]["overall_mae_w"] == 683.24
    assert data["models"]["seq2point"]["false_positive_by_category"]["water_pump"] == 0.0


def test_timetable_seed_edit_and_waste_rules():
    _ensure_seeded()
    client = TestClient(app)

    res = client.get("/api/v1/classrooms")
    assert res.status_code == 200
    body = res.json()
    assert body["timezone"] == "Asia/Kolkata"
    assert body["operating_hours"] == {"start": "09:00", "end": "17:00"}
    assert len(body["classrooms"]) == 4

    c1, c2, c3, c4 = body["classrooms"]
    assert [c["class_name"] for c in body["classrooms"]] == ["Class A", "Class B", "Class C", "Class D"]
    # Verify independent timetables (P1 differs between Class A and Class B)
    c1_p1 = next(e for e in c1["timetable"] if e["period_label"] == "P1")
    c2_p1 = next(e for e in c2["timetable"] if e["period_label"] == "P1")
    assert c1_p1["activity_type"] == "regular_class"
    assert c2_p1["activity_type"] == "library"

    # Verify break and lunch slots exist
    assert any(e["period_label"] == "Lunch" and e["is_break"] for e in c1["timetable"])
    assert any(e["period_label"] == "Short Break" and e["is_break"] for e in c1["timetable"])

    # Clean existing test timetable alerts first
    db = SessionLocal()
    try:
        db.query(TimetableWasteAlert).delete()
        db.commit()
    finally:
        db.close()

    # 1. Sub-threshold instantaneous reading (1 min < 5 min AC grace) -> 0 alerts
    ts_lib = datetime(2026, 12, 10, 14, 15, tzinfo=IST).isoformat()
    ac_on = [
        {
            "appliance_id": "acad_ac_1",
            "name": "Classroom 1 Split AC",
            "category": "ac_system",
            "building_id": "academic_block",
            "room_id": "acad_class_1",
            "is_on": True,
            "current_power_kw": 1.5,
        }
    ]
    sub_res = client.post(
        "/api/v1/timetables/check",
        json={"ts": ts_lib, "duration_override_minutes": 1.0, "appliance_overrides": ac_on},
    )
    assert sub_res.status_code == 200
    assert sub_res.json()["alerts_created"] == 0

    # 2. Library period in Classroom 1 (14:00-15:00) past 5 min grace -> alert created
    hit_res = client.post(
        "/api/v1/timetables/check",
        json={"ts": ts_lib, "duration_override_minutes": 8.0, "appliance_overrides": ac_on},
    )
    assert hit_res.status_code == 200
    assert hit_res.json()["alerts_created"] == 1
    assert hit_res.json()["alerts"][0]["classroom_name"] == "Classroom 1"
    assert hit_res.json()["alerts"][0]["scheduled_activity"] == "Library"

    # 3. Duplicate prevention on repeated check
    dup_res = client.post(
        "/api/v1/timetables/check",
        json={"ts": ts_lib, "duration_override_minutes": 12.0, "appliance_overrides": ac_on},
    )
    assert dup_res.status_code == 200
    assert dup_res.json()["alerts_created"] == 0
    assert dup_res.json()["alerts_updated"] == 1

    # 4. Lab period check: at 11:30 Class A has Laboratory -> lab_equip_1 ON is valid (0 lab alerts),
    # while at 13:30 (Lunch) NO classroom has Laboratory -> lab_equip_1 ON triggers alert
    lab_on = [
        {
            "appliance_id": "lab_equip_1",
            "name": "Networking Lab Racks & Benches",
            "category": "lab_equipment",
            "building_id": "computer_lab",
            "room_id": "lab_equip_room",
            "is_on": True,
            "current_power_kw": 2.0,
        }
    ]
    ts_lab_ok = datetime(2026, 12, 10, 11, 30, tzinfo=IST).isoformat()
    ok_lab = client.post(
        "/api/v1/timetables/check",
        json={"ts": ts_lab_ok, "duration_override_minutes": 10.0, "appliance_overrides": lab_on},
    )
    assert ok_lab.status_code == 200
    assert ok_lab.json()["alerts_created"] == 0

    ts_lunch = datetime(2026, 12, 10, 13, 30, tzinfo=IST).isoformat()
    bad_lab = client.post(
        "/api/v1/timetables/check",
        json={"ts": ts_lunch, "duration_override_minutes": 10.0, "appliance_overrides": lab_on},
    )
    assert bad_lab.status_code == 200
    assert bad_lab.json()["alerts_created"] == 1
    assert bad_lab.json()["alerts"][0]["appliance_id"] == "lab_equip_1"

    # 5. Approved event suppresses Classroom 2 alert during P1 (09:00-10:00 Library)
    ev_res = client.post(
        "/api/v1/timetables/approved-events",
        json={
            "classroom_code": "classroom_2",
            "event_date": "2026-12-10",
            "start_time": "09:00:00",
            "end_time": "10:00:00",
            "title": "Guest Seminar",
        },
    )
    assert ev_res.status_code == 200
    ev_id = ev_res.json()["id"]

    c2_ac_on = [
        {
            "appliance_id": "acad_c2_ac",
            "name": "Classroom 2 Split AC",
            "category": "ac_system",
            "building_id": "academic_block",
            "room_id": "acad_class_2",
            "is_on": True,
            "current_power_kw": 1.5,
        }
    ]
    ts_p1 = datetime(2026, 12, 10, 9, 20, tzinfo=IST).isoformat()
    suppressed = client.post(
        "/api/v1/timetables/check",
        json={"ts": ts_p1, "duration_override_minutes": 10.0, "appliance_overrides": c2_ac_on},
    )
    assert suppressed.status_code == 200
    assert suppressed.json()["alerts_created"] == 0

    # Cleanup approved event & edit persistence check
    client.delete(f"/api/v1/timetables/approved-events/{ev_id}")
    upd = client.put(f"/api/v1/timetables/{c1_p1['id']}", json={"notes": "Persistence check"})
    assert upd.status_code == 200
    recheck = client.get("/api/v1/timetables?classroom_code=classroom_1").json()["timetables"][0]["timetable"]
    assert any(e["id"] == c1_p1["id"] and e["notes"] == "Persistence check" for e in recheck)
    client.put(f"/api/v1/timetables/{c1_p1['id']}", json={"notes": None})

    # Cleanup test alerts
    db = SessionLocal()
    try:
        db.query(TimetableWasteAlert).delete()
        db.commit()
    finally:
        db.close()


def test_live_demo_lifecycle_and_isolation():
    _ensure_seeded()
    client = TestClient(app)

    # Start -> executes Step 1
    s1 = client.post("/api/v1/demo/start")
    assert s1.status_code == 200
    assert s1.json()["current_step"] == 1
    assert s1.json()["status"] == "running"

    # Pause -> stays paused on Step 1 even if /step is called
    p = client.post("/api/v1/demo/pause")
    assert p.status_code == 200
    assert p.json()["status"] == "paused"
    no_adv = client.post("/api/v1/demo/step")
    assert no_adv.json()["current_step"] == 1

    # Resume -> advances to Step 2 (COMBED)
    r = client.post("/api/v1/demo/resume")
    assert r.status_code == 200
    assert r.json()["current_step"] == 2
    assert r.json()["step_results"]["2"]["train_range"]["samples"] == 58133

    # Advance through remaining steps 3..9
    for expected in range(3, 10):
        st = client.post("/api/v1/demo/step")
        assert st.status_code == 200
        assert st.json()["current_step"] == expected
    assert st.json()["status"] == "completed"

    # Restart resets back to Step 1
    rst = client.post("/api/v1/demo/restart")
    assert rst.status_code == 200
    assert rst.json()["current_step"] == 1

    # Exit cleans up isolated demo alerts and returns to idle
    ex = client.post("/api/v1/demo/exit")
    assert ex.status_code == 200
    assert ex.json()["status"] == "idle"
    assert ex.json()["current_step"] == 0

    db = SessionLocal()
    try:
        remaining_demo = db.query(TimetableWasteAlert).filter(TimetableWasteAlert.is_demo.is_(True)).count()
        assert remaining_demo == 0
    finally:
        db.close()
