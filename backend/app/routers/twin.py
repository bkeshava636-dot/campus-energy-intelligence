"""FastAPI router for the 3D Digital Campus Twin."""

from __future__ import annotations

from typing import Any, Dict, List, Optional
import uuid
import pandas as pd
from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel, Field

from app.twin_bridge import (
    TARGET_CATEGORIES,
    estimate_categories_with_meta,
    twin_runtime,
)
from simulator.scenarios import ScenarioEvent


router = APIRouter(prefix="/api/v1/twin", tags=["3D Digital Twin"])


class ApplianceStateRequest(BaseModel):
    enabled: bool


class AppliancePowerRequest(BaseModel):
    rated_power_kw: float = Field(gt=0.0, le=100.0)


class SimulatorControlRequest(BaseModel):
    action: str
    steps: int = 1


class ScenarioInjectRequest(BaseModel):
    scenario_type: str
    building_id: str
    affected_appliance_id: Optional[str] = None
    duration_minutes: int = 120
    intensity: float = 1.3
    include_pump_telemetry: bool = False


def _latest_snapshots():
    agg = twin_runtime.sim.history.aggregate_meter
    gt = twin_runtime.sim.history.appliance_ground_truth
    bg = twin_runtime.sim.history.background_load
    sol = twin_runtime.sim.history.solar_generation
    latest_ts = pd.Timestamp(agg["timestamp"].max())

    agg_by_b = {
        str(r["building_id"]): {
            "aggregate_power_kw": float(r["aggregate_power_kw"]),
            "aggregate_energy_kwh": float(r["aggregate_energy_kwh"]),
        }
        for _, r in agg[agg["timestamp"] == latest_ts].iterrows()
    }
    gt_by_app = {
        str(r["appliance_id"]): {
            "building_id": str(r["building_id"]),
            "category": str(r["appliance_category"]),
            "actual_power_kw": float(r["actual_power_kw"]),
            "actual_energy_kwh": float(r["actual_energy_kwh"]),
            "on_off_state": bool(r["on_off_state"]),
        }
        for _, r in gt[gt["timestamp"] == latest_ts].iterrows()
    }
    bg_by_b = {str(r["building_id"]): float(r["background_power_kw"]) for _, r in bg[bg["timestamp"] == latest_ts].iterrows()}
    sol_by_b = {str(r["building_id"]): float(r["solar_power_kw"]) for _, r in sol[sol["timestamp"] == latest_ts].iterrows()}
    return latest_ts, agg_by_b, gt_by_app, bg_by_b, sol_by_b


def _active_alerts(latest_ts: pd.Timestamp, gt_by_app: Dict[str, Dict[str, Any]], nilm_by_b: Dict[str, Dict[str, float]]) -> List[Dict[str, Any]]:
    alerts: List[Dict[str, Any]] = []
    for ev in twin_runtime.sim.events:
        if ev.scenario_type == "normal_operation":
            continue
        if not (ev.start_timestamp <= latest_ts < ev.end_timestamp):
            continue
        b_id, f_id, r_id = twin_runtime.app_loc_map.get(ev.affected_appliance_id or "", (ev.building_id, "", ""))
        if not r_id:
            fl = twin_runtime.layouts[ev.building_id].floors[0]
            f_id, r_id = fl.floor_id, fl.rooms[0].room_id
        alerts.append(
            {
                "alert_id": f"alert_{ev.scenario_id}",
                "severity": "critical" if ev.scenario_type == "ac_after_hours" else "warning",
                "type": ev.scenario_type.replace("_", " ").title(),
                "building_id": b_id,
                "floor_id": f_id,
                "room_id": r_id,
                "appliance_id": ev.affected_appliance_id,
                "estimated_power_kw": round(nilm_by_b.get(b_id, {}).get("ac_system", 1.4), 2),
                "evidence": "Detected via simulator scenario & aggregate meter pattern (no occupancy sensor attached).",
                "timestamp": latest_ts.isoformat(),
            }
        )
    return alerts


@router.get("/hierarchy")
def get_twin_hierarchy(model_name: Optional[str] = Query(None, pattern="^(threshold|fhmm|seq2point)$")) -> Dict[str, Any]:
    resolved_model = model_name if isinstance(model_name, str) and model_name else None
    latest_ts, agg_by_b, gt_by_app, bg_by_b, sol_by_b = _latest_snapshots()
    nilm_by_b: Dict[str, Dict[str, float]] = {}
    nilm_meta: Optional[Dict[str, Any]] = None
    for bid, metrics in agg_by_b.items():
        cats, meta_dict = estimate_categories_with_meta(
            bid, metrics["aggregate_power_kw"], latest_ts, model_name=resolved_model
        )
        nilm_by_b[bid] = cats
        if nilm_meta is None:
            nilm_meta = meta_dict
    alerts = _active_alerts(latest_ts, gt_by_app, nilm_by_b)
    alert_by_app = {a["appliance_id"]: a for a in alerts if a.get("appliance_id")}
    alert_by_room = {a["room_id"]: a for a in alerts if a.get("room_id")}

    buildings_payload = []
    for bid, b_layout in twin_runtime.layouts.items():
        b_cfg = twin_runtime.config.buildings[bid]
        app_cfg_map = {a.appliance_id: a for a in b_cfg.appliances}
        floors_payload = []
        appliances_on = 0
        active_rooms = 0

        for fl in b_layout.floors:
            rooms_payload = []
            floor_kw = 0.0
            for rm in fl.rooms:
                apps_payload = []
                room_kw = 0.0
                room_has_on = False
                for aid in rm.appliance_ids:
                    acfg = app_cfg_map[aid]
                    gt = gt_by_app.get(aid, {})
                    is_on = bool(gt.get("on_off_state", False))
                    act_kw = float(gt.get("actual_power_kw", 0.0))
                    if is_on:
                        appliances_on += 1
                        room_has_on = True
                    room_kw += act_kw
                    apps_payload.append(
                        {
                            "id": aid,
                            "name": acfg.name,
                            "category": acfg.category,
                            "building_id": bid,
                            "floor_id": fl.floor_id,
                            "room_id": rm.room_id,
                            "rated_power_kw": acfg.rated_power_kw,
                            "enabled": acfg.enabled,
                            "operating_state": "ON" if is_on else "OFF",
                            "actual_power_kw": round(act_kw, 3),
                            "actual_energy_kwh": round(float(gt.get("actual_energy_kwh", 0.0)), 5),
                            "last_state_change": twin_runtime.last_state_change.get(aid, latest_ts.isoformat()),
                            "alert": alert_by_app.get(aid),
                        }
                    )
                if room_has_on:
                    active_rooms += 1
                floor_kw += room_kw
                rooms_payload.append(
                    {
                        "id": rm.room_id,
                        "floor_id": fl.floor_id,
                        "building_id": bid,
                        "name": rm.name,
                        "room_type": rm.room_type,
                        "x": rm.x,
                        "z": rm.z,
                        "width": rm.width,
                        "depth": rm.depth,
                        "total_power_kw": round(room_kw, 3),
                        "alert": alert_by_room.get(rm.room_id),
                        "appliances": apps_payload,
                    }
                )
            floors_payload.append(
                {
                    "id": fl.floor_id,
                    "building_id": bid,
                    "floor_number": fl.floor_number,
                    "name": fl.name,
                    "elevation_m": fl.elevation_m,
                    "height_m": fl.height_m,
                    "total_power_kw": round(floor_kw, 3),
                    "rooms": rooms_payload,
                }
            )

        b_agg = agg_by_b.get(bid, {})
        buildings_payload.append(
            {
                "id": bid,
                "name": b_layout.name,
                "style": b_layout.style,
                "world_x": b_layout.world_x,
                "world_z": b_layout.world_z,
                "width": b_layout.width,
                "depth": b_layout.depth,
                "aggregate_power_kw": b_agg.get("aggregate_power_kw", 0.0),
                "aggregate_energy_kwh": b_agg.get("aggregate_energy_kwh", 0.0),
                "background_power_kw": bg_by_b.get(bid, 0.0),
                "solar_power_kw": sol_by_b.get(bid, 0.0),
                "appliances_on": appliances_on,
                "active_rooms": active_rooms,
                "operating_status": "Active" if appliances_on > 0 else "Standby",
                "nilm_estimates_kw": nilm_by_b.get(bid, {}),
                "floors": floors_payload,
            }
        )

    return {
        "campus_name": twin_runtime.config.campus_name,
        "timestamp": latest_ts.isoformat(),
        "simulator_status": twin_runtime.sim.status,
        "total_campus_power_kw": round(sum(b["aggregate_power_kw"] for b in buildings_payload), 3),
        "total_solar_power_kw": round(sum(b["solar_power_kw"] for b in buildings_payload), 3),
        "nilm_model_metadata": nilm_meta,
        "alerts": alerts,
        "buildings": buildings_payload,
    }


@router.post("/appliances/{appliance_id}/state")
def toggle_appliance(appliance_id: str, req: ApplianceStateRequest) -> Dict[str, Any]:
    if appliance_id not in twin_runtime.app_loc_map:
        raise HTTPException(status_code=404, detail="Appliance not found")
    bid, _, _ = twin_runtime.app_loc_map[appliance_id]
    b_cfg = twin_runtime.config.buildings[bid]
    target = next((a for a in b_cfg.appliances if a.appliance_id == appliance_id), None)
    if target is None:
        raise HTTPException(status_code=404, detail="Appliance config missing")

    with twin_runtime.lock:
        target.enabled = bool(req.enabled)
        twin_runtime.sim.events = [ev for ev in twin_runtime.sim.events if ev.scenario_id != f"manual_on_{appliance_id}"]
        if req.enabled:
            now = twin_runtime.sim.current_time
            sc_type = "ac_after_hours" if target.category == "ac_system" else "unexpected_overnight"
            twin_runtime.sim.add_scenario(
                ScenarioEvent(
                    scenario_id=f"manual_on_{appliance_id}",
                    scenario_type=sc_type,
                    building_id=bid,
                    affected_appliance_id=appliance_id,
                    start_timestamp=now,
                    end_timestamp=now + pd.Timedelta(hours=6),
                )
            )
        twin_runtime.last_state_change[appliance_id] = twin_runtime.sim.current_time.isoformat()
        twin_runtime.sim.advance_time(1)
    sync_twin_to_db()
    return get_twin_hierarchy()


@router.patch("/appliances/{appliance_id}/power")
def update_appliance_power(appliance_id: str, req: AppliancePowerRequest) -> Dict[str, Any]:
    if appliance_id not in twin_runtime.app_loc_map:
        raise HTTPException(status_code=404, detail="Appliance not found")
    bid, _, _ = twin_runtime.app_loc_map[appliance_id]
    b_cfg = twin_runtime.config.buildings[bid]
    target = next((a for a in b_cfg.appliances if a.appliance_id == appliance_id), None)
    if target is None:
        raise HTTPException(status_code=404, detail="Appliance config missing")

    with twin_runtime.lock:
        target.rated_power_kw = round(float(req.rated_power_kw), 3)
        twin_runtime._nilm_models.pop(bid, None)
        twin_runtime.last_state_change[appliance_id] = twin_runtime.sim.current_time.isoformat()
        twin_runtime.sim.advance_time(1)
    sync_twin_to_db()
    return get_twin_hierarchy()


@router.post("/control")
def control_sim(req: SimulatorControlRequest) -> Dict[str, Any]:
    act = req.action.lower()
    with twin_runtime.lock:
        if act == "start":
            twin_runtime.sim.start()
        elif act == "pause":
            twin_runtime.sim.pause()
        elif act == "resume":
            twin_runtime.sim.resume()
        elif act == "reset":
            twin_runtime.sim.reset()
            twin_runtime.sim.advance_time(6)
        elif act == "step":
            twin_runtime.sim.advance_time(max(1, min(req.steps, 60)))
        else:
            raise HTTPException(status_code=400, detail="Unsupported action")
    sync_twin_to_db()
    return get_twin_hierarchy()


@router.post("/scenarios")
def inject_twin_scenario(req: ScenarioInjectRequest) -> Dict[str, Any]:
    if req.building_id not in twin_runtime.layouts:
        raise HTTPException(status_code=404, detail="Unknown building_id")
    with twin_runtime.lock:
        now = twin_runtime.sim.current_time
        app_id = req.affected_appliance_id
        if app_id is None:
            b_cfg = twin_runtime.config.buildings.get(req.building_id)
            if b_cfg is not None:
                if "ac" in req.scenario_type:
                    match = next((a for a in b_cfg.appliances if a.category == "ac_system"), None)
                elif "pump" in req.scenario_type:
                    match = next((a for a in b_cfg.appliances if a.category == "water_pump"), None)
                else:
                    match = b_cfg.appliances[0] if b_cfg.appliances else None
                app_id = match.appliance_id if match else None
        ev = ScenarioEvent(
            scenario_id=f"sc_{uuid.uuid4().hex[:6]}",
            scenario_type=req.scenario_type,
            building_id=req.building_id,
            affected_appliance_id=app_id,
            start_timestamp=now,
            end_timestamp=now + pd.Timedelta(minutes=req.duration_minutes),
            intensity=req.intensity,
            include_pump_telemetry=req.include_pump_telemetry,
        )
        twin_runtime.sim.add_scenario(ev)
        twin_runtime.sim.advance_time(2)
    sync_twin_to_db()
    # Also persist a matching WasteAlert in main DB so the Waste Detection tab updates immediately
    from datetime import timezone
    from app.db import SessionLocal
    from app.models import Building, WasteAlert

    db = SessionLocal()
    try:
        b = db.query(Building).filter_by(code=req.building_id).first()
        if b is not None:
            ts = twin_runtime.sim.current_time.to_pydatetime().replace(tzinfo=timezone.utc)
            a_type = req.scenario_type
            exists = db.query(WasteAlert).filter_by(building_id=b.id, alert_type=a_type, detected_at=ts).first()
            if not exists:
                is_pump = "pump" in a_type
                db.add(
                    WasteAlert(
                        building_id=b.id,
                        detected_at=ts,
                        time_range_start=ts,
                        time_range_end=ev.end_timestamp.to_pydatetime().replace(tzinfo=timezone.utc),
                        alert_type=a_type,
                        severity="high" if "ac" in a_type else "medium",
                        confidence="high" if req.include_pump_telemetry else "medium",
                        category="water_pump" if is_pump else "ac",
                        issue_title=(
                            "Abnormal pump operation (simulated scenario)"
                            if is_pump
                            else "Possible AC operation after college hours (simulated)"
                        ),
                        estimated_power_kw=round(1.5 * req.intensity, 2),
                        estimated_extra_kwh=round(1.5 * req.intensity * (req.duration_minutes / 60.0), 2),
                        evidence={"scenario_id": ev.scenario_id, "building_id": req.building_id, "appliance_id": app_id},
                        has_occupancy_telemetry=False,
                        has_water_telemetry=bool(req.include_pump_telemetry),
                        suggested_action="Inspect appliance operating schedule in building",
                    )
                )
                db.commit()
    finally:
        db.close()
    return get_twin_hierarchy()


@router.delete("/scenarios")
def clear_twin_scenarios() -> Dict[str, Any]:
    with twin_runtime.lock:
        twin_runtime.sim.clear_scenarios()
        twin_runtime.sim.advance_time(1)
    return {"status": "cleared"}


@router.post("/sync")
def sync_twin_to_db() -> Dict[str, Any]:
    """Syncs latest simulator aggregate, isolated ground-truth, and context rows into the main DB."""
    from datetime import timezone
    from app.db import SessionLocal
    from app.models import AggregateMeterReading, Building, GroundTruthSubmeterReading, TelemetryContext

    cat_map = {
        "ac_system": "ac",
        "lighting": "lighting",
        "computers": "lab_equipment",
        "lab_equipment": "lab_equipment",
        "water_pump": "water_pump",
    }

    db = SessionLocal()
    try:
        b_map = {b.code: b.id for b in db.query(Building).all()}
        agg_df = twin_runtime.sim.history.aggregate_meter.tail(40)
        gt_df = twin_runtime.sim.history.appliance_ground_truth.tail(200)
        pump_df = twin_runtime.sim.history.pump_telemetry.tail(40) if hasattr(twin_runtime.sim.history, "pump_telemetry") else pd.DataFrame()

        agg_count = 0
        for _, r in agg_df.iterrows():
            bid = b_map.get(str(r["building_id"]))
            if bid is None:
                continue
            ts = pd.Timestamp(r["timestamp"]).to_pydatetime().replace(tzinfo=timezone.utc)
            ex = db.query(AggregateMeterReading).filter_by(building_id=bid, ts=ts, source_type="simulated").first()
            if ex:
                ex.total_power_w = float(r["aggregate_power_kw"]) * 1000.0
                ex.energy_kwh = float(r["aggregate_energy_kwh"])
            else:
                db.add(AggregateMeterReading(building_id=bid, ts=ts, total_power_w=float(r["aggregate_power_kw"]) * 1000.0, energy_kwh=float(r["aggregate_energy_kwh"]), source_type="simulated"))
                agg_count += 1

        gt_grouped = gt_df.copy()
        gt_grouped["mapped_cat"] = gt_grouped["appliance_category"].map(cat_map)
        gt_grouped = gt_grouped.dropna(subset=["mapped_cat"]).groupby(["building_id", "timestamp", "mapped_cat"], as_index=False)["actual_power_kw"].sum()
        gt_count = 0
        for _, r in gt_grouped.iterrows():
            bid = b_map.get(str(r["building_id"]))
            if bid is None:
                continue
            ts = pd.Timestamp(r["timestamp"]).to_pydatetime().replace(tzinfo=timezone.utc)
            cat = str(r["mapped_cat"])
            ex = db.query(GroundTruthSubmeterReading).filter_by(building_id=bid, ts=ts, category=cat, source_type="simulated").first()
            if ex:
                ex.actual_power_w = float(r["actual_power_kw"]) * 1000.0
            else:
                db.add(GroundTruthSubmeterReading(building_id=bid, ts=ts, category=cat, actual_power_w=float(r["actual_power_kw"]) * 1000.0, source_type="simulated"))
                gt_count += 1

        if not pump_df.empty:
            for _, r in pump_df.iterrows():
                bid = b_map.get(str(r["building_id"]))
                if bid is None:
                    continue
                ts = pd.Timestamp(r["timestamp"]).to_pydatetime().replace(tzinfo=timezone.utc)
                ex = db.query(TelemetryContext).filter_by(building_id=bid, ts=ts, source_type="simulated").first()
                if ex:
                    ex.water_flow_lpm = float(r["water_flow_lpm"])
                    ex.water_level_pct = float(r["water_level_pct"])
                else:
                    db.add(TelemetryContext(building_id=bid, ts=ts, water_flow_lpm=float(r["water_flow_lpm"]), water_level_pct=float(r["water_level_pct"]), source_type="simulated"))

        db.commit()
        return {"status": "synced", "aggregate_inserted": agg_count, "ground_truth_inserted": gt_count}
    finally:
        db.close()
