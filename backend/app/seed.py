from datetime import time
from sqlalchemy.orm import Session

from app.models import (
    Appliance,
    Building,
    Classroom,
    TimetableEntry,
    TimetableRuleConfig,
)


DEFAULT_BUILDINGS = [
    {
        "code": "academic_block",
        "name": "Academic Block",
        "open_time": time(9, 0),
        "close_time": time(18, 0),
        "max_capacity_kw": 40.0,
    },
    {
        "code": "computer_lab",
        "name": "Computer Laboratory",
        "open_time": time(9, 0),
        "close_time": time(18, 0),
        "max_capacity_kw": 35.0,
    },
    {
        "code": "library",
        "name": "Library",
        "open_time": time(8, 0),
        "close_time": time(21, 0),
        "max_capacity_kw": 25.0,
    },
    {
        "code": "hostel",
        "name": "Hostel",
        "open_time": time(0, 0),
        "close_time": time(23, 59),
        "max_capacity_kw": 50.0,
    },
]


def seed_defaults(db: Session) -> None:
    for b_data in DEFAULT_BUILDINGS:
        building = db.query(Building).filter(Building.code == b_data["code"]).first()
        if not building:
            building = Building(**b_data)
            db.add(building)
            db.flush()

            db.add_all(
                [
                    Appliance(
                        building_id=building.id,
                        name="AC System",
                        category="ac",
                        rated_power_w=1500.0,
                        is_flexible=False,
                    ),
                    Appliance(
                        building_id=building.id,
                        name="Lighting Circuit",
                        category="lighting",
                        rated_power_w=800.0,
                        is_flexible=False,
                    ),
                    Appliance(
                        building_id=building.id,
                        name="Lab Equipment",
                        category="lab_equipment",
                        rated_power_w=2000.0,
                        is_flexible=False,
                    ),
                    Appliance(
                        building_id=building.id,
                        name="Water Pump A",
                        category="water_pump",
                        rated_power_w=1000.0,
                        is_flexible=True,
                        min_run_minutes=120,
                        allowed_start_time=time(6, 0),
                        allowed_end_time=time(22, 0),
                    ),
                ]
            )
    seed_timetables(db)
    db.commit()


DEFAULT_TIME_SLOTS = [
    ("P1", time(9, 0), time(10, 0), False),
    ("P2", time(10, 0), time(11, 0), False),
    ("Short Break", time(11, 0), time(11, 15), True),
    ("P3", time(11, 15), time(12, 15), False),
    ("P4", time(12, 15), time(13, 15), False),
    ("Lunch", time(13, 15), time(14, 0), True),
    ("P5", time(14, 0), time(15, 0), False),
    ("P6", time(15, 0), time(16, 0), False),
    ("Short Break", time(16, 0), time(16, 15), True),
    ("P7", time(16, 15), time(17, 0), False),
]

DEFAULT_CLASSROOMS = [
    {
        "code": "classroom_1",
        "name": "Classroom 1",
        "class_name": "Class A",
        "building_code": "academic_block",
        "twin_room_id": "acad_class_1",
        "activities": {
            "P1": "regular_class",
            "P2": "regular_class",
            "P3": "laboratory",
            "P4": "regular_class",
            "P5": "library",
            "P6": "regular_class",
            "P7": "regular_class",
        },
    },
    {
        "code": "classroom_2",
        "name": "Classroom 2",
        "class_name": "Class B",
        "building_code": "academic_block",
        "twin_room_id": "acad_class_2",
        "activities": {
            "P1": "library",
            "P2": "regular_class",
            "P3": "regular_class",
            "P4": "laboratory",
            "P5": "regular_class",
            "P6": "library",
            "P7": "regular_class",
        },
    },
    {
        "code": "classroom_3",
        "name": "Classroom 3",
        "class_name": "Class C",
        "building_code": "academic_block",
        "twin_room_id": "acad_class_3",
        "activities": {
            "P1": "regular_class",
            "P2": "laboratory",
            "P3": "library",
            "P4": "regular_class",
            "P5": "regular_class",
            "P6": "regular_class",
            "P7": "library",
        },
    },
    {
        "code": "classroom_4",
        "name": "Classroom 4",
        "class_name": "Class D",
        "building_code": "academic_block",
        "twin_room_id": "acad_class_4",
        "activities": {
            "P1": "regular_class",
            "P2": "library",
            "P3": "regular_class",
            "P4": "regular_class",
            "P5": "laboratory",
            "P6": "regular_class",
            "P7": "regular_class",
        },
    },
]

DEFAULT_RULE_CONFIGS = {
    "ac": 5,
    "lighting": 5,
    "projector": 2,
    "lab_equipment": 5,
    "fans": 5,
}


def seed_timetables(db: Session) -> None:
    for c_data in DEFAULT_CLASSROOMS:
        classroom = db.query(Classroom).filter(Classroom.code == c_data["code"]).first()
        if not classroom:
            classroom = Classroom(
                code=c_data["code"],
                name=c_data["name"],
                class_name=c_data["class_name"],
                building_code=c_data["building_code"],
                twin_room_id=c_data["twin_room_id"],
                open_time=time(9, 0),
                close_time=time(17, 0),
            )
            db.add(classroom)
            db.flush()
            for label, start_t, end_t, is_brk in DEFAULT_TIME_SLOTS:
                act = "lunch" if label == "Lunch" else ("break" if is_brk else c_data["activities"][label])
                db.add(
                    TimetableEntry(
                        classroom_id=classroom.id,
                        period_label=label,
                        start_time=start_t,
                        end_time=end_t,
                        activity_type=act,
                        is_break=is_brk,
                        approved_event=False,
                    )
                )

    for cat, grace in DEFAULT_RULE_CONFIGS.items():
        existing_rule = db.query(TimetableRuleConfig).filter(TimetableRuleConfig.category == cat).first()
        if not existing_rule:
            db.add(TimetableRuleConfig(category=cat, grace_minutes=grace))
