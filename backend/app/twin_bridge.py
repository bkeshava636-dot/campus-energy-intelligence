"""3D Digital Campus Twin spatial hierarchy and simulator bridge."""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Tuple
import sys
import threading
import pandas as pd

SIMULATOR_ROOT = Path(__file__).resolve().parents[2] / "digital_campus_simulator"
if str(SIMULATOR_ROOT) not in sys.path:
    sys.path.insert(0, str(SIMULATOR_ROOT))

from simulator.config import (
    ApplianceConfig,
    CampusConfig,
    OperatingSchedule,
    TimeWindow,
    create_default_campus_config,
)
from simulator.engine import DigitalCampusSimulator
from simulator.scenarios import ScenarioEvent


TARGET_CATEGORIES = [
    "ac_system",
    "lighting",
    "water_pump",
    "lab_equipment",
    "computers",
    "general_load",
    "unknown_residual",
]


@dataclass
class RoomLayout:
    room_id: str
    floor_id: str
    building_id: str
    name: str
    room_type: str
    x: float
    z: float
    width: float
    depth: float
    appliance_ids: List[str] = field(default_factory=list)


@dataclass
class FloorLayout:
    floor_id: str
    building_id: str
    floor_number: int
    name: str
    elevation_m: float
    height_m: float
    rooms: List[RoomLayout] = field(default_factory=list)


@dataclass
class BuildingLayout:
    building_id: str
    name: str
    style: str
    world_x: float
    world_z: float
    width: float
    depth: float
    floors: List[FloorLayout] = field(default_factory=list)


def build_campus_hierarchy_and_config(
    sampling_interval_sec: int = 10,
    random_seed: int = 42,
) -> Tuple[CampusConfig, Dict[str, BuildingLayout], Dict[str, Tuple[str, str, str]]]:
    cfg = create_default_campus_config(sampling_interval_sec=sampling_interval_sec, random_seed=random_seed)
    tw = TimeWindow.from_hours

    acad_day = OperatingSchedule(weekday_windows=[tw(8.5, 17.5)], weekend_windows=[])
    acad_light = OperatingSchedule(weekday_windows=[tw(8.5, 18.0)], weekend_windows=[tw(9.5, 13.0)])
    lab_sess = OperatingSchedule(weekday_windows=[tw(9.0, 13.0), tw(14.0, 18.0)], weekend_windows=[])
    lib_sched = OperatingSchedule(weekday_windows=[tw(8.0, 22.0)], weekend_windows=[tw(9.0, 20.0)])
    hostel_eve = OperatingSchedule(
        weekday_windows=[tw(5.5, 9.0), tw(17.5, 24.0), tw(0.0, 1.0)],
        weekend_windows=[tw(6.0, 24.0), tw(0.0, 1.5)],
    )
    pump_sched = OperatingSchedule(
        weekday_windows=[tw(6.0, 8.5), tw(18.0, 20.5)],
        weekend_windows=[tw(6.5, 9.5), tw(18.0, 21.0)],
        cycle_period_minutes=60,
        cycle_on_minutes=25,
    )

    def make_app(app_id: str, name: str, cat: str, bid: str, kw: float, sched: OperatingSchedule) -> ApplianceConfig:
        return ApplianceConfig(
            appliance_id=app_id,
            name=name,
            category=cat,
            building_id=bid,
            rated_power_kw=kw,
            schedule=sched,
            min_load_factor=0.65 if cat in ("ac_system", "lab_equipment", "computers") else 0.85,
            max_load_factor=1.02,
            noise_std_pct=0.04,
        )

    cfg.buildings["academic_block"].appliances = [
        make_app("acad_rec_light", "Reception Lighting", "lighting", "academic_block", 0.4, acad_light),
        make_app("acad_rec_comp", "Reception Desk PC", "computers", "academic_block", 0.4, acad_day),
        make_app("acad_ac_1", "Classroom 1 Split AC", "ac_system", "academic_block", 1.5, OperatingSchedule(weekday_windows=[tw(9.0, 17.0)])),
        make_app("acad_c1_light", "Classroom 1 LED Lights", "lighting", "academic_block", 0.5, acad_light),
        make_app("acad_c1_fan", "Classroom 1 Ceiling Fans", "general_load", "academic_block", 0.4, acad_day),
        make_app("acad_c1_proj", "Classroom 1 Projector", "computers", "academic_block", 0.35, acad_day),
        make_app("acad_c2_ac", "Classroom 2 Split AC", "ac_system", "academic_block", 1.5, OperatingSchedule(weekday_windows=[tw(9.0, 17.0)])),
        make_app("acad_c2_light", "Classroom 2 LED Lights", "lighting", "academic_block", 0.5, acad_light),
        make_app("acad_c2_fan", "Classroom 2 Ceiling Fans", "general_load", "academic_block", 0.4, acad_day),
        make_app("acad_fac0_comp", "GF Faculty Workstations", "computers", "academic_block", 0.8, acad_day),
        make_app("acad_light_1", "GF Corridor Lighting", "lighting", "academic_block", 0.4, acad_light),
        make_app("acad_c3_ac", "Classroom 3 Split AC", "ac_system", "academic_block", 1.5, OperatingSchedule(weekday_windows=[tw(9.0, 17.0)])),
        make_app("acad_c3_light", "Classroom 3 LED Lights", "lighting", "academic_block", 0.5, acad_light),
        make_app("acad_c4_ac", "Classroom 4 Split AC", "ac_system", "academic_block", 1.5, OperatingSchedule(weekday_windows=[tw(9.0, 17.0)])),
        make_app("acad_c4_fan", "Classroom 4 Ceiling Fans", "general_load", "academic_block", 0.4, acad_day),
        make_app("acad_sem_ac", "Seminar Hall HVAC", "ac_system", "academic_block", 2.2, OperatingSchedule(weekday_windows=[tw(10.0, 16.5)])),
        make_app("acad_sem_proj", "Seminar Hall AV & Projector", "computers", "academic_block", 0.6, OperatingSchedule(weekday_windows=[tw(10.0, 16.5)])),
        make_app("acad_fac1_light", "1F Faculty & Corridor Lights", "lighting", "academic_block", 0.5, acad_light),
    ]

    cfg.buildings["computer_lab"].appliances = [
        make_app("lab_comp_1", "Lab 1 Workstation Cluster", "computers", "computer_lab", 2.4, lab_sess),
        make_app("lab_ac_1", "Lab 1 Precision AC", "ac_system", "computer_lab", 1.8, OperatingSchedule(weekday_windows=[tw(8.75, 18.0)])),
        make_app("lab_light_1", "Lab 1 Overhead Lights", "lighting", "computer_lab", 0.6, lab_sess),
        make_app("lab_2_comp", "Lab 2 Workstation Cluster", "computers", "computer_lab", 2.2, lab_sess),
        make_app("lab_2_fan", "Lab 2 Circulation Fans", "general_load", "computer_lab", 0.4, lab_sess),
        make_app("lab_equip_1", "Networking Lab Racks & Benches", "lab_equipment", "computer_lab", 2.0, OperatingSchedule(weekday_windows=[tw(9.5, 12.5), tw(14.5, 17.5)])),
        make_app("lab_srv_ac", "Server Room Cooling AC", "ac_system", "computer_lab", 1.6, OperatingSchedule(weekday_windows=[tw(0.0, 24.0)], weekend_windows=[tw(0.0, 24.0)])),
        make_app("lab_srv_rack", "Server Room Core Compute", "lab_equipment", "computer_lab", 1.8, OperatingSchedule(weekday_windows=[tw(0.0, 24.0)], weekend_windows=[tw(0.0, 24.0)])),
    ]

    cfg.buildings["library"].appliances = [
        make_app("lib_light_1", "Reading Hall Lighting", "lighting", "library", 1.2, lib_sched),
        make_app("lib_ac_1", "Reading Hall Central AC", "ac_system", "library", 2.5, OperatingSchedule(weekday_windows=[tw(9.5, 21.0)], weekend_windows=[tw(10.0, 19.0)])),
        make_app("lib_comp_1", "Digital Library Terminals", "computers", "library", 1.2, lib_sched),
        make_app("lib_stack_light", "Book Storage Stack Lights", "lighting", "library", 0.6, lib_sched),
        make_app("lib_staff_plug", "Staff Room Plug Loads", "general_load", "library", 0.5, lib_sched),
    ]

    cfg.buildings["hostel"].appliances = [
        make_app("hostel_common_1", "Common Hall TV & Coolers", "general_load", "hostel", 1.2, hostel_eve),
        make_app("hostel_common_light", "Common Hall Lighting", "lighting", "hostel", 0.6, hostel_eve),
        make_app("hostel_kitchen_load", "Kitchen Appliances & Exhaust", "general_load", "hostel", 1.6, OperatingSchedule(weekday_windows=[tw(6.5, 9.5), tw(12.0, 14.0), tw(19.0, 22.0)], weekend_windows=[tw(7.0, 10.5), tw(12.0, 14.5), tw(19.0, 22.5)])),
        make_app("hostel_pump_1", "Overhead Water Pump", "water_pump", "hostel", 1.0, pump_sched),
        make_app("hostel_gf_corr_light", "GF Corridor Lighting", "lighting", "hostel", 0.4, hostel_eve),
        make_app("hostel_fan_1", "Wing A Ceiling Fans", "general_load", "hostel", 1.1, hostel_eve),
        make_app("hostel_light_1", "Wing A Room Lighting", "lighting", "hostel", 0.8, hostel_eve),
        make_app("hostel_wingb_fan", "Wing B Ceiling Fans", "general_load", "hostel", 1.1, hostel_eve),
        make_app("hostel_1f_corr_light", "1F Corridor Lighting", "lighting", "hostel", 0.4, hostel_eve),
    ]

    layouts: Dict[str, BuildingLayout] = {
        "academic_block": BuildingLayout(
            building_id="academic_block",
            name="Academic Block",
            style="modern_academic",
            world_x=-26.0,
            world_z=-14.0,
            width=22.0,
            depth=14.0,
            floors=[
                FloorLayout(
                    floor_id="acad_f0",
                    building_id="academic_block",
                    floor_number=0,
                    name="Ground Floor",
                    elevation_m=0.0,
                    height_m=4.0,
                    rooms=[
                        RoomLayout("acad_reception", "acad_f0", "academic_block", "Reception", "reception", -7.5, -3.5, 6.0, 6.0, ["acad_rec_light", "acad_rec_comp"]),
                        RoomLayout("acad_classroom_1", "acad_f0", "academic_block", "Classroom 1", "classroom", 0.0, -3.5, 7.5, 6.0, ["acad_ac_1", "acad_c1_light", "acad_c1_fan", "acad_c1_proj"]),
                        RoomLayout("acad_classroom_2", "acad_f0", "academic_block", "Classroom 2", "classroom", 7.5, -3.5, 6.5, 6.0, ["acad_c2_ac", "acad_c2_light", "acad_c2_fan"]),
                        RoomLayout("acad_faculty_gf", "acad_f0", "academic_block", "Faculty Room (GF)", "office", -5.5, 3.8, 10.0, 5.2, ["acad_fac0_comp"]),
                        RoomLayout("acad_corridor_gf", "acad_f0", "academic_block", "Corridor (GF)", "corridor", 5.5, 3.8, 10.5, 5.2, ["acad_light_1"]),
                    ],
                ),
                FloorLayout(
                    floor_id="acad_f1",
                    building_id="academic_block",
                    floor_number=1,
                    name="First Floor",
                    elevation_m=4.2,
                    height_m=4.0,
                    rooms=[
                        RoomLayout("acad_classroom_3", "acad_f1", "academic_block", "Classroom 3", "classroom", -6.5, -3.5, 8.0, 6.0, ["acad_c3_ac", "acad_c3_light"]),
                        RoomLayout("acad_classroom_4", "acad_f1", "academic_block", "Classroom 4", "classroom", 2.0, -3.5, 8.0, 6.0, ["acad_c4_ac", "acad_c4_fan"]),
                        RoomLayout("acad_seminar_hall", "acad_f1", "academic_block", "Seminar Hall", "seminar", 4.5, 3.5, 11.5, 6.0, ["acad_sem_ac", "acad_sem_proj"]),
                        RoomLayout("acad_faculty_1f", "acad_f1", "academic_block", "Faculty Room & Corridor (1F)", "office", -6.0, 3.5, 9.0, 6.0, ["acad_fac1_light"]),
                    ],
                ),
            ],
        ),
        "computer_lab": BuildingLayout(
            building_id="computer_lab",
            name="Computer Laboratory",
            style="tech_glass",
            world_x=24.0,
            world_z=-14.0,
            width=20.0,
            depth=14.0,
            floors=[
                FloorLayout(
                    floor_id="lab_f0",
                    building_id="computer_lab",
                    floor_number=0,
                    name="Ground Floor",
                    elevation_m=0.0,
                    height_m=4.5,
                    rooms=[
                        RoomLayout("lab_1", "lab_f0", "computer_lab", "Computer Lab 1", "computer_lab", -5.0, -3.5, 9.5, 6.2, ["lab_comp_1", "lab_ac_1", "lab_light_1"]),
                        RoomLayout("lab_2", "lab_f0", "computer_lab", "Computer Lab 2", "computer_lab", 5.0, -3.5, 9.5, 6.2, ["lab_2_comp", "lab_2_fan"]),
                        RoomLayout("lab_net", "lab_f0", "computer_lab", "Networking Lab", "lab", -4.5, 3.5, 10.0, 6.0, ["lab_equip_1"]),
                        RoomLayout("lab_server", "lab_f0", "computer_lab", "Server Room", "server_room", 5.5, 3.5, 8.5, 6.0, ["lab_srv_ac", "lab_srv_rack"]),
                    ],
                ),
            ],
        ),
        "library": BuildingLayout(
            building_id="library",
            name="Library",
            style="atrium_dome",
            world_x=-24.0,
            world_z=18.0,
            width=20.0,
            depth=14.0,
            floors=[
                FloorLayout(
                    floor_id="lib_f0",
                    building_id="library",
                    floor_number=0,
                    name="Main Reading Level",
                    elevation_m=0.0,
                    height_m=5.0,
                    rooms=[
                        RoomLayout("lib_reading", "lib_f0", "library", "Reading Hall", "reading_hall", -4.5, -3.2, 10.5, 6.8, ["lib_light_1", "lib_ac_1"]),
                        RoomLayout("lib_comp_sec", "lib_f0", "library", "Computer Section", "computer_lab", 5.5, -3.2, 8.5, 6.8, ["lib_comp_1"]),
                        RoomLayout("lib_stacks", "lib_f0", "library", "Book Storage", "storage", -4.5, 3.8, 10.5, 5.5, ["lib_stack_light"]),
                        RoomLayout("lib_staff", "lib_f0", "library", "Staff Room", "office", 5.5, 3.8, 8.5, 5.5, ["lib_staff_plug"]),
                    ],
                ),
            ],
        ),
        "hostel": BuildingLayout(
            building_id="hostel",
            name="Hostel",
            style="residential_block",
            world_x=24.0,
            world_z=18.0,
            width=22.0,
            depth=14.0,
            floors=[
                FloorLayout(
                    floor_id="hostel_f0",
                    building_id="hostel",
                    floor_number=0,
                    name="Ground Floor",
                    elevation_m=0.0,
                    height_m=3.8,
                    rooms=[
                        RoomLayout("hostel_common", "hostel_f0", "hostel", "Common Hall", "common_hall", -5.5, -3.5, 10.0, 6.0, ["hostel_common_1", "hostel_common_light"]),
                        RoomLayout("hostel_kitchen", "hostel_f0", "hostel", "Kitchen", "kitchen", 5.5, -3.5, 9.5, 6.0, ["hostel_kitchen_load"]),
                        RoomLayout("hostel_utility", "hostel_f0", "hostel", "Utility Area", "utility", -5.5, 3.5, 9.0, 5.8, ["hostel_pump_1"]),
                        RoomLayout("hostel_corr_gf", "hostel_f0", "hostel", "Corridors (GF)", "corridor", 5.0, 3.5, 10.5, 5.8, ["hostel_gf_corr_light"]),
                    ],
                ),
                FloorLayout(
                    floor_id="hostel_f1",
                    building_id="hostel",
                    floor_number=1,
                    name="First Floor",
                    elevation_m=4.0,
                    height_m=3.8,
                    rooms=[
                        RoomLayout("hostel_wing_a", "hostel_f1", "hostel", "Dormitory Wing A", "dormitory", -5.5, -3.0, 10.0, 7.0, ["hostel_fan_1", "hostel_light_1"]),
                        RoomLayout("hostel_wing_b", "hostel_f1", "hostel", "Dormitory Wing B", "dormitory", 5.5, -3.0, 10.0, 7.0, ["hostel_wingb_fan"]),
                        RoomLayout("hostel_corr_1f", "hostel_f1", "hostel", "Corridors (1F)", "corridor", 0.0, 3.8, 20.0, 4.8, ["hostel_1f_corr_light"]),
                    ],
                ),
            ],
        ),
    }

    app_loc_map: Dict[str, Tuple[str, str, str]] = {}
    for bid, b_layout in layouts.items():
        for fl in b_layout.floors:
            for rm in fl.rooms:
                for aid in rm.appliance_ids:
                    app_loc_map[aid] = (bid, fl.floor_id, rm.room_id)

    return cfg, layouts, app_loc_map


def estimate_categories_with_meta(
    building_id: str,
    aggregate_power_kw: float,
    timestamp: pd.Timestamp,
    model_name: str | None = None,
) -> Tuple[Dict[str, float], Dict[str, Any]]:
    """NILM inference using ONLY aggregate meter readings (never reads ground truth)."""
    from ml.nilm.inference_service import infer_from_aggregate_records

    resolved = model_name if isinstance(model_name, str) and model_name else "fhmm"
    agg_df = twin_runtime.sim.history.aggregate_meter
    b_rows = agg_df[agg_df["building_id"] == building_id].tail(24)
    if b_rows.empty:
        records = [{"ts": timestamp.isoformat(), "total_power_w": aggregate_power_kw * 1000.0}]
    else:
        records = [
            {"ts": pd.Timestamp(r["timestamp"]).isoformat(), "total_power_w": float(r["aggregate_power_kw"]) * 1000.0}
            for _, r in b_rows.iterrows()
        ]

    fitted = twin_runtime.get_nilm_model(building_id) if resolved == "fhmm" else None
    pred_df, meta = infer_from_aggregate_records(
        records, model_name=resolved, source_type="simulated", fitted_model=fitted
    )
    last = pred_df.iloc[-1]
    cats = {
        "ac_system": round(float(last["ac"]) / 1000.0, 3),
        "lighting": round(float(last["lighting"]) / 1000.0, 3),
        "computers": 0.0,
        "lab_equipment": round(float(last["lab_equipment"]) / 1000.0, 3),
        "water_pump": round(float(last["water_pump"]) / 1000.0, 3),
        "general_load": 0.0,
        "unknown_residual": round(float(last["residual"]) / 1000.0, 3),
    }
    meta_dict = {
        "model_name": meta.model_name,
        "model_version": meta.model_version,
        "training_dataset": meta.training_dataset,
        "checkpoint_status": meta.checkpoint_status,
        "active_categories": meta.active_categories,
    }
    return cats, meta_dict


def estimate_categories_from_aggregate(
    building_id: str,
    aggregate_power_kw: float,
    timestamp: pd.Timestamp,
    model_name: str | None = None,
) -> Dict[str, float]:
    """Backwards-compatible wrapper returning category kW estimates only."""
    cats, _ = estimate_categories_with_meta(building_id, aggregate_power_kw, timestamp, model_name=model_name)
    return cats


class TwinRuntime:
    """Shared simulator + 3D Twin runtime with thread-safe lock and cached NILM models."""

    def __init__(self) -> None:
        self.lock = threading.Lock()
        self.config, self.layouts, self.app_loc_map = build_campus_hierarchy_and_config()
        self.sim = DigitalCampusSimulator(
            config=self.config,
            start_time=pd.Timestamp("2026-01-05 11:00:00"),
            max_history_steps=360,
        )
        self.last_state_change: Dict[str, str] = {}
        self._nilm_models: Dict[str, object] = {}
        self.sim.advance_time(24)

    def get_nilm_model(self, building_id: str):
        if building_id not in self._nilm_models:
            from ml.nilm.models import FhmmNilmModel

            model = FhmmNilmModel()
            b_cfg = self.config.buildings.get(building_id)
            if b_cfg is not None:
                cat_map = {
                    "ac_system": "ac",
                    "lighting": "lighting",
                    "computers": "lab_equipment",
                    "lab_equipment": "lab_equipment",
                    "water_pump": "water_pump",
                }
                totals_w: Dict[str, List[float]] = {c: [] for c in ("ac", "lighting", "lab_equipment", "water_pump")}
                for a in b_cfg.appliances:
                    mapped = cat_map.get(a.category)
                    if mapped:
                        totals_w[mapped].append(float(a.rated_power_kw) * 1000.0)
                active = []
                for cat in ("ac", "lighting", "lab_equipment", "water_pump"):
                    vals = totals_w[cat]
                    if not vals:
                        model.states[cat] = [0.0]
                    else:
                        active.append(cat)
                        s_sum = sum(vals)
                        model.states[cat] = sorted(list({0.0, round(s_sum * 0.5, 1), round(s_sum, 1)}))
                model.active_categories = active or ["ac", "lighting", "lab_equipment"]
                model.background_states = [0.0, 500.0, 1500.0, 3000.0]
            self._nilm_models[building_id] = model
        return self._nilm_models[building_id]


twin_runtime = TwinRuntime()
