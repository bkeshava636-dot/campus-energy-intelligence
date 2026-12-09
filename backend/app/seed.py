from datetime import time
from sqlalchemy.orm import Session

from app.models import Appliance, Building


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
    db.commit()
