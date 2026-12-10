"""Timetable-aware classroom and laboratory energy waste detection engine.

Uses Asia/Kolkata timezone for college operating hours (09:00–17:00) and
distinguishes "scheduled unoccupied" from "confirmed physically empty".
"""

from __future__ import annotations

from datetime import datetime, time
from typing import Any, Iterable, Optional
from zoneinfo import ZoneInfo

IST = ZoneInfo("Asia/Kolkata")

UNOCCUPIED_ACTIVITIES = {"library", "laboratory", "break", "lunch", "free_period"}
ALWAYS_ON_EXEMPT_APPLIANCES = {"lab_srv_ac", "lab_srv_rack"}


def normalize_rule_category(category: str, appliance_id: str = "", appliance_name: str = "") -> str:
    """Map twin appliance categories/names to configurable persistence categories."""
    aid = appliance_id.lower()
    aname = appliance_name.lower()
    if "proj" in aid or "projector" in aname:
        return "projector"
    if "fan" in aid or "fan" in aname:
        return "fans"
    if category in ("ac_system", "ac"):
        return "ac"
    if category == "lighting":
        return "lighting"
    if category == "lab_equipment":
        return "lab_equipment"
    return category


def to_ist(ts: datetime) -> datetime:
    """Convert a naive (assumed UTC) or tz-aware datetime to Asia/Kolkata."""
    if ts.tzinfo is None:
        return ts.replace(tzinfo=ZoneInfo("UTC")).astimezone(IST)
    return ts.astimezone(IST)


def find_active_slot(entries: Iterable[Any], current_t: time) -> Optional[Any]:
    """Return the TimetableEntry whose [start_time, end_time) contains current_t."""
    for e in entries:
        if e.start_time <= current_t < e.end_time:
            return e
    return None


def has_approved_event(
    approved_events: Iterable[Any],
    classroom_id: int,
    ts_ist: datetime,
    active_slot: Optional[Any],
) -> bool:
    """Check whether an approved special event suppresses timetable waste alerts."""
    if active_slot is not None and (
        getattr(active_slot, "approved_event", False)
        or getattr(active_slot, "activity_type", "") == "special_event"
    ):
        return True
    cur_date = ts_ist.date()
    cur_t = ts_ist.time()
    for ev in approved_events:
        if ev.classroom_id == classroom_id and ev.event_date == cur_date:
            if ev.start_time <= cur_t < ev.end_time:
                return True
    return False


def evaluate_timetable_snapshot(
    ts: datetime,
    classrooms: list[Any],
    approved_events: list[Any],
    grace_by_category: dict[str, int],
    appliance_states: list[dict[str, Any]],
    violation_tracker: dict[tuple[str, str], datetime],
    duration_override_minutes: Optional[float] = None,
) -> list[dict[str, Any]]:
    """Evaluate expected vs. actual appliance states across all classrooms and lab equipment.

    Returns a list of candidate alert dicts that have exceeded their category's
    configurable persistence threshold.
    """
    ts_ist = to_ist(ts)
    cur_t = ts_ist.time()
    app_by_room: dict[str, list[dict[str, Any]]] = {}
    lab_apps: list[dict[str, Any]] = []

    for app in appliance_states:
        aid = str(app.get("appliance_id", ""))
        if aid in ALWAYS_ON_EXEMPT_APPLIANCES:
            continue
        rid = str(app.get("room_id", ""))
        app_by_room.setdefault(rid, []).append(app)
        if app.get("category") == "lab_equipment":
            lab_apps.append(app)

    candidates: list[dict[str, Any]] = []
    any_lab_scheduled = False

    for cls in classrooms:
        slot = find_active_slot(cls.timetable_entries, cur_t)
        if slot is not None and slot.activity_type == "laboratory":
            any_lab_scheduled = True

        approved = has_approved_event(approved_events, cls.id, ts_ist, slot)
        if approved:
            # Clear tracked violations for this classroom when an approved event is active
            for app in app_by_room.get(cls.twin_room_id, []):
                violation_tracker.pop((cls.code, str(app.get("appliance_id", ""))), None)
            continue

        outside_hours = not (cls.open_time <= cur_t < cls.close_time)
        activity_label = "After Hours" if outside_hours else (slot.activity_type if slot else "Unscheduled")
        expects_off = outside_hours or (slot is not None and slot.activity_type in UNOCCUPIED_ACTIVITIES)

        for app in app_by_room.get(cls.twin_room_id, []):
            aid = str(app.get("appliance_id", ""))
            aname = str(app.get("name", aid))
            rule_cat = normalize_rule_category(str(app.get("category", "")), aid, aname)
            is_on = bool(app.get("is_on")) or float(app.get("current_power_kw", 0.0)) > 0.05
            power_kw = float(app.get("current_power_kw", 0.0))
            key = (cls.code, aid)

            if not expects_off or not is_on:
                violation_tracker.pop(key, None)
                continue

            first_seen = violation_tracker.setdefault(key, ts_ist)
            elapsed_min = (
                float(duration_override_minutes)
                if duration_override_minutes is not None
                else max(0.0, (ts_ist - first_seen).total_seconds() / 60.0)
            )
            grace = int(grace_by_category.get(rule_cat, 5))
            if elapsed_min < grace:
                continue

            est_kwh = round(power_kw * (max(elapsed_min, 1.0) / 60.0), 3)
            act_display = activity_label.replace("_", " ").title()
            candidates.append(
                {
                    "classroom_id": cls.id,
                    "classroom_name": cls.name,
                    "class_name": cls.class_name,
                    "scheduled_activity": act_display,
                    "appliance_id": aid,
                    "appliance_name": aname,
                    "category": rule_cat,
                    "expected_state": "OFF",
                    "actual_state": "ON",
                    "power_kw": round(power_kw, 3),
                    "start_time": first_seen,
                    "last_seen_at": ts_ist,
                    "duration_minutes": round(elapsed_min, 1),
                    "estimated_extra_kwh": est_kwh,
                    "severity": "high" if rule_cat == "ac" or power_kw >= 1.2 else "medium",
                    "evidence": {
                        "occupancy_status": "scheduled_unoccupied",
                        "confirmed_physically_empty": False,
                        "grace_minutes": grace,
                        "slot_period": slot.period_label if slot else "After Hours",
                        "timezone": "Asia/Kolkata",
                    },
                    "suggested_action": (
                        "Verify whether the classroom is being used for an approved activity. "
                        "Turn off unnecessary appliances if appropriate."
                    ),
                }
            )

    # Reverse laboratory check: lab equipment ON when NO classroom is scheduled for laboratory
    lab_grace = int(grace_by_category.get("lab_equipment", 5))
    for app in lab_apps:
        aid = str(app.get("appliance_id", ""))
        aname = str(app.get("name", aid))
        is_on = bool(app.get("is_on")) or float(app.get("current_power_kw", 0.0)) > 0.05
        power_kw = float(app.get("current_power_kw", 0.0))
        key = ("computer_lab", aid)

        if any_lab_scheduled or not is_on:
            violation_tracker.pop(key, None)
            continue

        first_seen = violation_tracker.setdefault(key, ts_ist)
        elapsed_min = (
            float(duration_override_minutes)
            if duration_override_minutes is not None
            else max(0.0, (ts_ist - first_seen).total_seconds() / 60.0)
        )
        if elapsed_min < lab_grace:
            continue

        est_kwh = round(power_kw * (max(elapsed_min, 1.0) / 60.0), 3)
        candidates.append(
            {
                "classroom_id": None,
                "classroom_name": "Computer Laboratory",
                "class_name": "No Class Scheduled",
                "scheduled_activity": "Unscheduled Lab",
                "appliance_id": aid,
                "appliance_name": aname,
                "category": "lab_equipment",
                "expected_state": "OFF",
                "actual_state": "ON",
                "power_kw": round(power_kw, 3),
                "start_time": first_seen,
                "last_seen_at": ts_ist,
                "duration_minutes": round(elapsed_min, 1),
                "estimated_extra_kwh": est_kwh,
                "severity": "high" if power_kw >= 1.5 else "medium",
                "evidence": {
                    "occupancy_status": "scheduled_unoccupied",
                    "confirmed_physically_empty": False,
                    "grace_minutes": lab_grace,
                    "slot_period": "No Active Lab Session",
                    "timezone": "Asia/Kolkata",
                },
                "suggested_action": (
                    "Unexpected laboratory equipment operation detected outside scheduled lab hours. "
                    "Verify lab occupancy or shut down idle racks/benches."
                ),
            }
        )

    return candidates
