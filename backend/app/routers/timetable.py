"""Classroom Timetable & Timetable-Aware Energy Waste Detection Router."""

from __future__ import annotations

from datetime import date, datetime, time, timezone
from typing import Any, Literal, Optional
import threading

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session, joinedload

from app.db import get_db
from app.models import (
    ApprovedClassroomEvent,
    Classroom,
    TimetableEntry,
    TimetableRuleConfig,
    TimetableWasteAlert,
)
from app.routers.twin import get_twin_hierarchy, twin_runtime
from ml.anomaly.timetable_engine import evaluate_timetable_snapshot

router = APIRouter(prefix="/api/v1", tags=["timetable"])

ActivityType = Literal[
    "regular_class",
    "laboratory",
    "library",
    "break",
    "lunch",
    "free_period",
    "special_event",
]
TimetableAlertAction = Literal["confirmed", "rejected", "resolved"]

_violation_lock = threading.Lock()
_violation_tracker: dict[tuple[str, str], datetime] = {}


class TimetableEntryIn(BaseModel):
    classroom_code: str
    period_label: str = Field(min_length=1, max_length=64)
    start_time: time
    end_time: time
    activity_type: ActivityType
    is_break: bool = False
    approved_event: bool = False
    notes: Optional[str] = None


class TimetableEntryUpdate(BaseModel):
    period_label: Optional[str] = Field(default=None, min_length=1, max_length=64)
    start_time: Optional[time] = None
    end_time: Optional[time] = None
    activity_type: Optional[ActivityType] = None
    is_break: Optional[bool] = None
    approved_event: Optional[bool] = None
    notes: Optional[str] = None


class ApprovedEventIn(BaseModel):
    classroom_code: str
    event_date: date
    start_time: time
    end_time: time
    title: str = Field(min_length=1, max_length=200)
    approved_by: str = "campus_admin"


class RuleUpdateIn(BaseModel):
    grace_minutes: int = Field(ge=0, le=60)


class TimetableCheckIn(BaseModel):
    ts: Optional[datetime] = None
    duration_override_minutes: Optional[float] = Field(default=None, ge=0.0, le=240.0)
    appliance_overrides: Optional[list[dict[str, Any]]] = None
    is_demo: bool = False


class TimetableAlertPatch(BaseModel):
    status: TimetableAlertAction
    reviewed_by: str = "campus_admin"


def _serialize_entry(e: TimetableEntry) -> dict[str, Any]:
    return {
        "id": e.id,
        "classroom_id": e.classroom_id,
        "period_label": e.period_label,
        "start_time": e.start_time.strftime("%H:%M"),
        "end_time": e.end_time.strftime("%H:%M"),
        "activity_type": e.activity_type,
        "is_break": e.is_break,
        "approved_event": e.approved_event,
        "notes": e.notes,
    }


def _serialize_classroom(c: Classroom) -> dict[str, Any]:
    entries = sorted(c.timetable_entries, key=lambda x: x.start_time)
    return {
        "id": c.id,
        "code": c.code,
        "name": c.name,
        "class_name": c.class_name,
        "building_code": c.building_code,
        "twin_room_id": c.twin_room_id,
        "open_time": c.open_time.strftime("%H:%M"),
        "close_time": c.close_time.strftime("%H:%M"),
        "timetable": [_serialize_entry(e) for e in entries],
    }


def _serialize_alert(a: TimetableWasteAlert) -> dict[str, Any]:
    return {
        "id": a.id,
        "classroom_id": a.classroom_id,
        "classroom_name": a.classroom_name,
        "class_name": a.class_name,
        "scheduled_activity": a.scheduled_activity,
        "appliance_id": a.appliance_id,
        "appliance_name": a.appliance_name,
        "category": a.category,
        "expected_state": a.expected_state,
        "actual_state": a.actual_state,
        "power_kw": a.power_kw,
        "start_time": a.start_time.isoformat(),
        "last_seen_at": a.last_seen_at.isoformat(),
        "duration_minutes": a.duration_minutes,
        "estimated_extra_kwh": a.estimated_extra_kwh,
        "severity": a.severity,
        "evidence": a.evidence,
        "suggested_action": a.suggested_action,
        "status": a.status,
        "is_demo": a.is_demo,
        "reviewed_by": a.reviewed_by,
        "reviewed_at": a.reviewed_at.isoformat() if a.reviewed_at else None,
    }


def _collect_twin_appliance_states() -> tuple[datetime, list[dict[str, Any]]]:
    hierarchy = get_twin_hierarchy()
    sim_time_raw = hierarchy.get("timestamp")
    ts = datetime.fromisoformat(sim_time_raw) if sim_time_raw else datetime.now(timezone.utc)
    if ts.tzinfo is None:
        ts = ts.replace(tzinfo=timezone.utc)
    states: list[dict[str, Any]] = []
    for b in hierarchy.get("buildings", []):
        for fl in b.get("floors", []):
            for rm in fl.get("rooms", []):
                for app in rm.get("appliances", []):
                    states.append(
                        {
                            "appliance_id": app.get("id", ""),
                            "name": app.get("name", ""),
                            "category": app.get("category", "general_load"),
                            "building_id": b.get("id", ""),
                            "room_id": rm.get("id", ""),
                            "is_on": bool(app.get("is_on", False)),
                            "current_power_kw": float(app.get("current_power_kw", 0.0)),
                        }
                    )
    return ts, states


def execute_timetable_check(
    db: Session,
    ts: Optional[datetime] = None,
    duration_override_minutes: Optional[float] = None,
    appliance_overrides: Optional[list[dict[str, Any]]] = None,
    is_demo: bool = False,
) -> dict[str, Any]:
    classrooms = db.query(Classroom).options(joinedload(Classroom.timetable_entries)).order_by(Classroom.code).all()
    approved = db.query(ApprovedClassroomEvent).all()
    rules = {r.category: r.grace_minutes for r in db.query(TimetableRuleConfig).all()}

    twin_ts, states = _collect_twin_appliance_states()
    check_ts = ts or twin_ts
    if appliance_overrides is not None:
        states = appliance_overrides

    with _violation_lock:
        candidates = evaluate_timetable_snapshot(
            ts=check_ts,
            classrooms=classrooms,
            approved_events=approved,
            grace_by_category=rules,
            appliance_states=states,
            violation_tracker=_violation_tracker,
            duration_override_minutes=duration_override_minutes,
        )

    created = 0
    updated = 0
    persisted: list[dict[str, Any]] = []

    for c in candidates:
        c["evidence"]["is_demo"] = is_demo
        existing = (
            db.query(TimetableWasteAlert)
            .filter_by(
                classroom_name=c["classroom_name"],
                appliance_id=c["appliance_id"],
                scheduled_activity=c["scheduled_activity"],
                status="pending_confirmation",
                is_demo=is_demo,
            )
            .first()
        )
        if existing:
            existing.last_seen_at = c["last_seen_at"]
            existing.duration_minutes = max(existing.duration_minutes, c["duration_minutes"])
            existing.power_kw = c["power_kw"]
            existing.estimated_extra_kwh = max(existing.estimated_extra_kwh, c["estimated_extra_kwh"])
            existing.evidence = c["evidence"]
            updated += 1
            persisted.append(_serialize_alert(existing))
        else:
            row = TimetableWasteAlert(**c, is_demo=is_demo, status="pending_confirmation")
            db.add(row)
            db.flush()
            created += 1
            persisted.append(_serialize_alert(row))

    db.commit()
    return {
        "checked_at": check_ts.isoformat(),
        "alerts_created": created,
        "alerts_updated": updated,
        "active_candidates": len(candidates),
        "alerts": persisted,
    }


@router.get("/classrooms")
def list_classrooms(db: Session = Depends(get_db)):
    classrooms = db.query(Classroom).options(joinedload(Classroom.timetable_entries)).order_by(Classroom.code).all()
    rules = {r.category: r.grace_minutes for r in db.query(TimetableRuleConfig).all()}
    return {
        "timezone": "Asia/Kolkata",
        "operating_hours": {"start": "09:00", "end": "17:00"},
        "grace_rules_minutes": rules,
        "classrooms": [_serialize_classroom(c) for c in classrooms],
    }


@router.get("/timetables")
def get_timetables(classroom_code: Optional[str] = None, db: Session = Depends(get_db)):
    q = db.query(Classroom).options(joinedload(Classroom.timetable_entries)).order_by(Classroom.code)
    if classroom_code:
        q = q.filter(Classroom.code == classroom_code)
    rows = q.all()
    if classroom_code and not rows:
        raise HTTPException(status_code=404, detail="Classroom not found")
    return {"timetables": [_serialize_classroom(c) for c in rows]}


@router.post("/timetables")
def create_timetable_entry(payload: TimetableEntryIn, db: Session = Depends(get_db)):
    if payload.end_time <= payload.start_time:
        raise HTTPException(status_code=422, detail="end_time must be after start_time")
    cls = db.query(Classroom).filter(Classroom.code == payload.classroom_code).first()
    if not cls:
        raise HTTPException(status_code=404, detail="Classroom not found")
    dup = (
        db.query(TimetableEntry)
        .filter_by(classroom_id=cls.id, start_time=payload.start_time, end_time=payload.end_time)
        .first()
    )
    if dup:
        raise HTTPException(status_code=409, detail="Timetable slot already exists for this classroom")
    entry = TimetableEntry(
        classroom_id=cls.id,
        period_label=payload.period_label,
        start_time=payload.start_time,
        end_time=payload.end_time,
        activity_type=payload.activity_type,
        is_break=payload.is_break,
        approved_event=payload.approved_event,
        notes=payload.notes,
    )
    db.add(entry)
    db.commit()
    db.refresh(entry)
    return _serialize_entry(entry)


@router.put("/timetables/{entry_id}")
def update_timetable_entry(entry_id: int, payload: TimetableEntryUpdate, db: Session = Depends(get_db)):
    entry = db.query(TimetableEntry).filter(TimetableEntry.id == entry_id).first()
    if not entry:
        raise HTTPException(status_code=404, detail="Timetable entry not found")
    for field, val in payload.model_dump(exclude_unset=True).items():
        setattr(entry, field, val)
    if entry.end_time <= entry.start_time:
        raise HTTPException(status_code=422, detail="end_time must be after start_time")
    db.commit()
    db.refresh(entry)
    return _serialize_entry(entry)


@router.delete("/timetables/{entry_id}")
def delete_timetable_entry(entry_id: int, db: Session = Depends(get_db)):
    entry = db.query(TimetableEntry).filter(TimetableEntry.id == entry_id).first()
    if not entry:
        raise HTTPException(status_code=404, detail="Timetable entry not found")
    db.delete(entry)
    db.commit()
    return {"status": "deleted", "id": entry_id}


@router.get("/timetables/rules")
def get_timetable_rules(db: Session = Depends(get_db)):
    rules = db.query(TimetableRuleConfig).order_by(TimetableRuleConfig.category).all()
    return {"rules": [{"category": r.category, "grace_minutes": r.grace_minutes} for r in rules]}


@router.put("/timetables/rules/{category}")
def update_timetable_rule(category: str, payload: RuleUpdateIn, db: Session = Depends(get_db)):
    rule = db.query(TimetableRuleConfig).filter(TimetableRuleConfig.category == category).first()
    if not rule:
        rule = TimetableRuleConfig(category=category, grace_minutes=payload.grace_minutes)
        db.add(rule)
    else:
        rule.grace_minutes = payload.grace_minutes
    db.commit()
    return {"category": rule.category, "grace_minutes": rule.grace_minutes}


@router.get("/timetables/approved-events")
def list_approved_events(db: Session = Depends(get_db)):
    events = db.query(ApprovedClassroomEvent).order_by(ApprovedClassroomEvent.event_date.desc()).all()
    return {
        "events": [
            {
                "id": ev.id,
                "classroom_id": ev.classroom_id,
                "event_date": ev.event_date.isoformat(),
                "start_time": ev.start_time.strftime("%H:%M"),
                "end_time": ev.end_time.strftime("%H:%M"),
                "title": ev.title,
                "approved_by": ev.approved_by,
            }
            for ev in events
        ]
    }


@router.post("/timetables/approved-events")
def create_approved_event(payload: ApprovedEventIn, db: Session = Depends(get_db)):
    if payload.end_time <= payload.start_time:
        raise HTTPException(status_code=422, detail="end_time must be after start_time")
    cls = db.query(Classroom).filter(Classroom.code == payload.classroom_code).first()
    if not cls:
        raise HTTPException(status_code=404, detail="Classroom not found")
    ev = ApprovedClassroomEvent(
        classroom_id=cls.id,
        event_date=payload.event_date,
        start_time=payload.start_time,
        end_time=payload.end_time,
        title=payload.title,
        approved_by=payload.approved_by,
        created_at=datetime.now(timezone.utc),
    )
    db.add(ev)
    db.commit()
    db.refresh(ev)
    return {
        "id": ev.id,
        "classroom_id": ev.classroom_id,
        "classroom_code": cls.code,
        "event_date": ev.event_date.isoformat(),
        "start_time": ev.start_time.strftime("%H:%M"),
        "end_time": ev.end_time.strftime("%H:%M"),
        "title": ev.title,
    }


@router.delete("/timetables/approved-events/{event_id}")
def delete_approved_event(event_id: int, db: Session = Depends(get_db)):
    ev = db.query(ApprovedClassroomEvent).filter(ApprovedClassroomEvent.id == event_id).first()
    if not ev:
        raise HTTPException(status_code=404, detail="Approved event not found")
    db.delete(ev)
    db.commit()
    return {"status": "deleted", "id": event_id}


@router.post("/timetables/check")
def check_timetable_waste(payload: TimetableCheckIn = TimetableCheckIn(), db: Session = Depends(get_db)):
    return execute_timetable_check(
        db=db,
        ts=payload.ts,
        duration_override_minutes=payload.duration_override_minutes,
        appliance_overrides=payload.appliance_overrides,
        is_demo=payload.is_demo,
    )


@router.get("/timetables/alerts")
def list_timetable_alerts(
    include_demo: bool = Query(True),
    status: Optional[str] = Query(None),
    db: Session = Depends(get_db),
):
    q = db.query(TimetableWasteAlert)
    if not include_demo:
        q = q.filter(TimetableWasteAlert.is_demo.is_(False))
    if status:
        q = q.filter(TimetableWasteAlert.status == status)
    rows = q.order_by(TimetableWasteAlert.last_seen_at.desc()).limit(100).all()
    return {"alerts": [_serialize_alert(a) for a in rows]}


@router.patch("/timetables/alerts/{alert_id}")
def patch_timetable_alert(alert_id: int, payload: TimetableAlertPatch, db: Session = Depends(get_db)):
    alert = db.query(TimetableWasteAlert).filter(TimetableWasteAlert.id == alert_id).first()
    if not alert:
        raise HTTPException(status_code=404, detail="Timetable alert not found")
    alert.status = payload.status
    alert.reviewed_by = payload.reviewed_by
    alert.reviewed_at = datetime.now(timezone.utc)
    db.commit()
    db.refresh(alert)
    return _serialize_alert(alert)
