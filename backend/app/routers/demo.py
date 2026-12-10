"""URJASETU Live Campus Demonstration Controller (9 deterministic backend-backed steps)."""

from __future__ import annotations

from datetime import date, datetime, timezone
from pathlib import Path
from typing import Any, Optional
import json
import threading
from zoneinfo import ZoneInfo

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session, joinedload

from app.db import get_db
from app.models import (
    AggregateMeterReading,
    Building,
    Classroom,
    TimetableWasteAlert,
)
from app.routers.analytics import get_demand_forecast, get_nilm_validation, run_nilm_inference, run_optimisation
from app.routers.timetable import execute_timetable_check
from app.routers.twin import get_twin_hierarchy, sync_twin_to_db, twin_runtime
from app.schemas import OptimiseRequestIn

router = APIRouter(prefix="/api/v1/demo", tags=["demo"])

IST = ZoneInfo("Asia/Kolkata")
RESULTS_DIR = Path(__file__).resolve().parents[2] / "experiments" / "results"

DEMO_STEPS = [
    {"step": 1, "title": "Normal Campus Operation", "building": "academic_block"},
    {"step": 2, "title": "COMBED Dataset Demonstration", "building": "academic_block"},
    {"step": 3, "title": "Classroom Timetable Monitoring", "building": "academic_block"},
    {"step": 4, "title": "Classroom Energy Waste Scenario", "building": "academic_block"},
    {"step": 5, "title": "Laboratory Energy Scenario", "building": "computer_lab"},
    {"step": 6, "title": "NILM Accuracy Demonstration", "building": "academic_block"},
    {"step": 7, "title": "Demand Forecasting", "building": "academic_block"},
    {"step": 8, "title": "Solar Optimisation", "building": "hostel"},
    {"step": 9, "title": "Final Campus Summary", "building": "all"},
]


class DemoSessionState:
    def __init__(self) -> None:
        self.lock = threading.Lock()
        self.status: str = "idle"  # idle | running | paused | completed | error
        self.current_step: int = 0
        self.seed: int = 42
        self.message: str = "Ready to start URJASETU Live Campus Demonstration."
        self.error: Optional[str] = None
        self.failed_step: Optional[int] = None
        self.step_results: dict[int, dict[str, Any]] = {}
        self.events_generated: list[dict[str, Any]] = []
        self.alerts_generated: list[dict[str, Any]] = []
        self.started_at: Optional[str] = None
        self.updated_at: Optional[str] = None

    def snapshot(self) -> dict[str, Any]:
        return {
            "title": "URJASETU Live Campus Demonstration",
            "status": self.status,
            "current_step": self.current_step,
            "total_steps": len(DEMO_STEPS),
            "progress_pct": round((self.current_step / len(DEMO_STEPS)) * 100.0, 1),
            "current_step_info": DEMO_STEPS[self.current_step - 1] if 1 <= self.current_step <= len(DEMO_STEPS) else None,
            "steps": DEMO_STEPS,
            "seed": self.seed,
            "message": self.message,
            "error": self.error,
            "failed_step": self.failed_step,
            "events_generated": self.events_generated,
            "alerts_generated": self.alerts_generated,
            "step_results": self.step_results,
            "started_at": self.started_at,
            "updated_at": self.updated_at,
        }


demo_state = DemoSessionState()


def _cleanup_demo_artifacts(db: Session) -> None:
    with twin_runtime.lock:
        twin_runtime.sim.clear_scenarios()
    db.query(TimetableWasteAlert).filter(TimetableWasteAlert.is_demo.is_(True)).delete()
    db.commit()


def _execute_step(step_num: int, db: Session) -> dict[str, Any]:
    """Execute one deterministic step using real backend services."""
    if step_num == 1:
        with twin_runtime.lock:
            twin_runtime.sim.reset()
            twin_runtime.sim.advance_time(12)
        sync_twin_to_db()
        hierarchy = get_twin_hierarchy()
        nilm_res = run_nilm_inference(code="academic_block", model_name="fhmm", source_type="simulated", db=db)
        return {
            "banner": "All campus buildings are operating normally.",
            "sim_time": hierarchy.get("timestamp"),
            "buildings": [
                {"id": b["id"], "name": b["name"], "power_kw": b.get("aggregate_power_kw", 0.0)}
                for b in hierarchy.get("buildings", [])
            ],
            "nilm_inference": nilm_res,
        }

    if step_num == 2:
        nilm_path = RESULTS_DIR / "nilm_combed_academic_block.json"
        if not nilm_path.exists():
            raise RuntimeError("COMBED experiment artifact nilm_combed_academic_block.json not found.")
        combed = json.loads(nilm_path.read_text(encoding="utf-8"))
        return {
            "banner": "AI model benchmarked using the IIITD COMBED dataset.",
            "is_offline_benchmark": True,
            "dataset_name": combed.get("dataset_name"),
            "sampling_interval": combed.get("sampling_interval"),
            "train_range": combed.get("train_range"),
            "test_range": combed.get("test_range"),
            "submeter_coverage_pct": 47.06,
            "missing_categories": combed.get("missing_categories", ["water_pump"]),
            "models": {
                k: {
                    "overall_mae_w": v.get("overall_mae_w"),
                    "fraction_energy_explained": v.get("fraction_energy_explained"),
                    "residual_fraction": v.get("residual_fraction"),
                    "per_category": v.get("per_category"),
                }
                for k, v in combed.get("models", {}).items()
            },
        }

    if step_num == 3:
        classrooms = db.query(Classroom).options(joinedload(Classroom.timetable_entries)).order_by(Classroom.code).all()
        demo_time_1415 = datetime(2026, 12, 10, 14, 15, tzinfo=IST)
        slots_at_1415 = []
        for cls in classrooms:
            slot = next((e for e in cls.timetable_entries if e.start_time <= demo_time_1415.time() < e.end_time), None)
            slots_at_1415.append(
                {
                    "classroom": cls.name,
                    "class_name": cls.class_name,
                    "period": slot.period_label if slot else "After Hours",
                    "activity": slot.activity_type if slot else "after_hours",
                    "expected_classroom_appliances": "OFF (Scheduled Unoccupied)"
                    if slot and slot.activity_type in {"library", "laboratory", "break", "lunch", "free_period"}
                    else "ON (Class Active)",
                }
            )
        return {
            "banner": "Timetable slots evaluated across all four classrooms (Asia/Kolkata).",
            "simulated_clock_ist": demo_time_1415.strftime("%Y-%m-%d %H:%M IST"),
            "classroom_slots": slots_at_1415,
        }

    if step_num == 4:
        # Classroom 1 has Library at 14:00–15:00; inject AC + Lighting ON > 5 min persistence
        demo_ts = datetime(2026, 12, 10, 14, 20, tzinfo=IST)
        overrides = [
            {
                "appliance_id": "acad_ac_1",
                "name": "Classroom 1 Split AC",
                "category": "ac_system",
                "building_id": "academic_block",
                "room_id": "acad_class_1",
                "is_on": True,
                "current_power_kw": 1.52,
            },
            {
                "appliance_id": "acad_c1_light",
                "name": "Classroom 1 LED Lights",
                "category": "lighting",
                "building_id": "academic_block",
                "room_id": "acad_class_1",
                "is_on": True,
                "current_power_kw": 0.48,
            },
        ]
        res = execute_timetable_check(
            db=db,
            ts=demo_ts,
            duration_override_minutes=12.0,
            appliance_overrides=overrides,
            is_demo=True,
        )
        demo_state.events_generated.append(
            {"step": 4, "type": "classroom_library_waste", "classroom": "Classroom 1", "ts": demo_ts.isoformat()}
        )
        demo_state.alerts_generated.extend(res["alerts"])
        return {
            "banner": "Energy waste detected in Classroom 1.",
            "scheduled_activity": "Library (14:00–15:00)",
            "alerts": res["alerts"],
        }

    if step_num == 5:
        # First verify normal lab session at 11:30 (Class A in Laboratory) -> 0 lab alerts
        lab_active_ts = datetime(2026, 12, 10, 11, 30, tzinfo=IST)
        lab_on = [
            {
                "appliance_id": "lab_equip_1",
                "name": "Networking Lab Racks & Benches",
                "category": "lab_equipment",
                "building_id": "computer_lab",
                "room_id": "lab_equip_room",
                "is_on": True,
                "current_power_kw": 1.95,
            }
        ]
        normal_lab_res = execute_timetable_check(
            db=db,
            ts=lab_active_ts,
            duration_override_minutes=10.0,
            appliance_overrides=lab_on,
            is_demo=True,
        )
        # Then check during Lunch (13:30) when NO classroom is scheduled for laboratory
        unscheduled_lab_ts = datetime(2026, 12, 10, 13, 30, tzinfo=IST)
        waste_lab_res = execute_timetable_check(
            db=db,
            ts=unscheduled_lab_ts,
            duration_override_minutes=10.0,
            appliance_overrides=lab_on,
            is_demo=True,
        )
        demo_state.events_generated.append(
            {"step": 5, "type": "unscheduled_lab_equipment", "room": "Computer Laboratory", "ts": unscheduled_lab_ts.isoformat()}
        )
        demo_state.alerts_generated.extend(waste_lab_res["alerts"])
        return {
            "banner": "Unexpected laboratory equipment operation detected.",
            "normal_session_alerts": len(normal_lab_res["alerts"]),
            "unscheduled_session_alerts": waste_lab_res["alerts"],
        }

    if step_num == 6:
        val = get_nilm_validation(code="academic_block", source_type="simulated", model_name="fhmm", db=db)
        return {
            "banner": "Aggregate-only NILM evaluated against isolated ground truth.",
            "ground_truth_leaked": False,
            "validation": val,
        }

    if step_num == 7:
        fcst = get_demand_forecast(code="academic_block", source_type="simulated", db=db)
        if not fcst.get("has_forecast"):
            fcst = get_demand_forecast(code="academic_block", source_type="combed", db=db)
            fcst["demo_note"] = "Using COMBED hourly dataset because <48 simulated hours exist in current session."
        return {
            "banner": "Next 24-hour electricity demand forecast generated.",
            "forecast": fcst,
        }

    if step_num == 8:
        opt = run_optimisation(
            OptimiseRequestIn(
                building_code="hostel",
                target_date=date(2026, 12, 10),
                appliance_name="Water Pump A",
                required_hours=2,
                allowed_start_hour=6,
                allowed_end_hour=22,
            ),
            db=db,
        )
        return {
            "banner": "Advisory solar & tariff-aware schedule generated (OR-Tools).",
            "advisory_only": True,
            "optimisation": opt,
        }

    if step_num == 9:
        hierarchy = get_twin_hierarchy()
        total_kw = round(sum(float(b.get("aggregate_power_kw", 0.0)) for b in hierarchy.get("buildings", [])), 2)
        opt_step = demo_state.step_results.get(8, {}).get("optimisation", {})
        savings_inr = float(opt_step.get("expected_savings_inr", 0.0))
        extra_kwh = round(sum(float(a.get("estimated_extra_kwh", 0.0)) for a in demo_state.alerts_generated), 2)
        # India CEA grid emission factor 0.82 kg CO2 / kWh (clearly marked as estimated)
        est_co2_kg = round(extra_kwh * 0.82, 2)
        return {
            "banner": "URJASETU Live Campus Demonstration Summary (Simulated + Offline Benchmarks).",
            "total_campus_power_kw": total_kw,
            "buildings": [
                {"id": b["id"], "name": b["name"], "total_power_kw": b.get("aggregate_power_kw", 0.0)}
                for b in hierarchy.get("buildings", [])
            ],
            "nilm_summary": demo_state.step_results.get(1, {}).get("nilm_inference"),
            "timetable_alerts_count": len(demo_state.alerts_generated),
            "estimated_avoidable_waste_kwh": extra_kwh,
            "estimated_carbon_impact_kg_co2": est_co2_kg,
            "emission_factor_note": "Estimated using 0.82 kg CO2/kWh emission factor (advisory only).",
            "estimated_tariff_savings_inr": savings_inr,
            "is_simulated": True,
        }

    raise HTTPException(status_code=400, detail=f"Invalid demo step {step_num}")


@router.get("/status")
def get_demo_status():
    with demo_state.lock:
        return demo_state.snapshot()


@router.post("/start")
def start_demo(db: Session = Depends(get_db)):
    with demo_state.lock:
        _cleanup_demo_artifacts(db)
        demo_state.status = "running"
        demo_state.current_step = 0
        demo_state.error = None
        demo_state.failed_step = None
        demo_state.step_results = {}
        demo_state.events_generated = []
        demo_state.alerts_generated = []
        now_iso = datetime.now(timezone.utc).isoformat()
        demo_state.started_at = now_iso
        demo_state.updated_at = now_iso
        demo_state.message = "Demo started. Executing Step 1..."
    return step_demo(db=db)


@router.post("/step")
def step_demo(db: Session = Depends(get_db)):
    with demo_state.lock:
        if demo_state.status == "paused":
            return demo_state.snapshot()
        if demo_state.status == "completed":
            return demo_state.snapshot()
        next_step = demo_state.failed_step if demo_state.status == "error" and demo_state.failed_step else demo_state.current_step + 1
        if next_step > len(DEMO_STEPS):
            demo_state.status = "completed"
            demo_state.message = "All 9 demonstration steps completed."
            return demo_state.snapshot()
        try:
            demo_state.status = "running"
            demo_state.error = None
            demo_state.failed_step = None
            result = _execute_step(next_step, db)
            demo_state.current_step = next_step
            demo_state.step_results[next_step] = result
            demo_state.updated_at = datetime.now(timezone.utc).isoformat()
            demo_state.message = result.get("banner", DEMO_STEPS[next_step - 1]["title"])
            if next_step == len(DEMO_STEPS):
                demo_state.status = "completed"
        except Exception as exc:
            demo_state.status = "error"
            demo_state.failed_step = next_step
            demo_state.error = str(exc)
            demo_state.updated_at = datetime.now(timezone.utc).isoformat()
            demo_state.message = f"Step {next_step} failed: {exc}"
        return demo_state.snapshot()


@router.post("/pause")
def pause_demo():
    with demo_state.lock:
        if demo_state.status == "running":
            demo_state.status = "paused"
            demo_state.updated_at = datetime.now(timezone.utc).isoformat()
            demo_state.message = f"Paused at Step {demo_state.current_step}."
        return demo_state.snapshot()


@router.post("/resume")
def resume_demo(db: Session = Depends(get_db)):
    with demo_state.lock:
        if demo_state.status in ("paused", "error"):
            demo_state.status = "running"
            demo_state.error = None
            demo_state.updated_at = datetime.now(timezone.utc).isoformat()
    return step_demo(db=db)


@router.post("/restart")
def restart_demo(db: Session = Depends(get_db)):
    return start_demo(db=db)


@router.post("/exit")
def exit_demo(db: Session = Depends(get_db)):
    with demo_state.lock:
        _cleanup_demo_artifacts(db)
        demo_state.status = "idle"
        demo_state.current_step = 0
        demo_state.error = None
        demo_state.failed_step = None
        demo_state.step_results = {}
        demo_state.events_generated = []
        demo_state.alerts_generated = []
        demo_state.updated_at = datetime.now(timezone.utc).isoformat()
        demo_state.message = "Exited Live Demo and cleaned up isolated demo records."
        return demo_state.snapshot()
