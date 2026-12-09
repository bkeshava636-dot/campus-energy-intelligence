"""Configuration models and default virtual campus definitions."""

from __future__ import annotations

from dataclasses import dataclass, field, asdict
from typing import Any, Dict, List, Optional, Tuple
import json


APPLIANCE_CATEGORIES: Dict[str, Dict[str, Any]] = {
    "ac_system": {
        "label": "AC Systems",
        "default_rated_power_kw": 1.5,
        "behavior": "variable_cycling",
    },
    "lighting": {
        "label": "Lighting Circuits",
        "default_rated_power_kw": 0.8,
        "behavior": "stable_scheduled",
    },
    "water_pump": {
        "label": "Water Pumps",
        "default_rated_power_kw": 1.0,
        "behavior": "duty_cycle",
    },
    "lab_equipment": {
        "label": "Laboratory Equipment",
        "default_rated_power_kw": 2.0,
        "behavior": "variable_intensity",
    },
    "computers": {
        "label": "Computers",
        "default_rated_power_kw": 1.2,
        "behavior": "utilization_based",
    },
    "general_load": {
        "label": "General / Fans / Other Loads",
        "default_rated_power_kw": 0.6,
        "behavior": "variable_moderate",
    },
}

SCENARIO_TYPES: Dict[str, str] = {
    "normal_operation": "Scenario A – Normal Campus Operation",
    "ac_after_hours": "Scenario B – AC Running After College Hours",
    "long_pump_operation": "Scenario C – Unusually Long Pump Operation",
    "unexpected_overnight": "Scenario D – Unexpected Overnight Consumption",
    "increased_lab_activity": "Scenario E – Increased Laboratory Activity",
    "weekend_operation": "Scenario F – Weekend Operation",
}


@dataclass
class TimeWindow:
    """Represents an active daily time window (start_hour, end_hour) in 24h decimal or HH:MM."""

    start_minute: int  # minutes from midnight [0, 1440)
    end_minute: int    # minutes from midnight (0, 1440]; if <= start_minute, wraps past midnight

    def to_dict(self) -> Dict[str, int]:
        return {"start_minute": self.start_minute, "end_minute": self.end_minute}

    @classmethod
    def from_hours(cls, start_hour: float, end_hour: float) -> "TimeWindow":
        return cls(
            start_minute=int(round(start_hour * 60)) % 1440,
            end_minute=int(round(end_hour * 60)) if end_hour == 24 else int(round(end_hour * 60)) % 1440,
        )


@dataclass
class OperatingSchedule:
    """Weekly operating schedule for a building or appliance."""

    weekday_windows: List[TimeWindow] = field(default_factory=list)
    weekend_windows: List[TimeWindow] = field(default_factory=list)
    # Optional duty-cycle parameters (primarily for water pumps)
    cycle_period_minutes: Optional[int] = None
    cycle_on_minutes: Optional[int] = None

    def to_dict(self) -> Dict[str, Any]:
        return {
            "weekday_windows": [w.to_dict() for w in self.weekday_windows],
            "weekend_windows": [w.to_dict() for w in self.weekend_windows],
            "cycle_period_minutes": self.cycle_period_minutes,
            "cycle_on_minutes": self.cycle_on_minutes,
        }


@dataclass
class ApplianceConfig:
    """Configuration for a simulated appliance or appliance group."""

    appliance_id: str
    name: str
    category: str
    building_id: str
    rated_power_kw: float
    schedule: OperatingSchedule
    enabled: bool = True
    min_load_factor: float = 0.65
    max_load_factor: float = 1.05
    noise_std_pct: float = 0.04
    operating_duration_minutes: Optional[int] = None
    description: str = ""

    def to_dict(self) -> Dict[str, Any]:
        return {
            "appliance_id": self.appliance_id,
            "name": self.name,
            "category": self.category,
            "building_id": self.building_id,
            "rated_power_kw": self.rated_power_kw,
            "schedule": self.schedule.to_dict(),
            "enabled": self.enabled,
            "min_load_factor": self.min_load_factor,
            "max_load_factor": self.max_load_factor,
            "noise_std_pct": self.noise_std_pct,
            "operating_duration_minutes": self.operating_duration_minutes,
            "description": self.description,
        }


@dataclass
class SolarConfig:
    """Rooftop solar PV configuration for a building."""

    building_id: str
    capacity_kw: float
    enabled: bool = True
    sunrise_hour: float = 6.0
    sunset_hour: float = 18.5
    peak_efficiency: float = 0.88
    cloud_variability: float = 0.15

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


@dataclass
class BuildingConfig:
    """Configuration for an independent virtual campus building."""

    building_id: str
    name: str
    building_type: str
    operating_schedule: OperatingSchedule
    background_base_kw: float
    background_noise_std_kw: float
    appliances: List[ApplianceConfig] = field(default_factory=list)
    solar: Optional[SolarConfig] = None
    nominal_voltage_v: float = 415.0  # 3-phase campus building supply (synthetic)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "building_id": self.building_id,
            "name": self.name,
            "building_type": self.building_type,
            "operating_schedule": self.operating_schedule.to_dict(),
            "background_base_kw": self.background_base_kw,
            "background_noise_std_kw": self.background_noise_std_kw,
            "appliances": [a.to_dict() for a in self.appliances],
            "solar": self.solar.to_dict() if self.solar else None,
            "nominal_voltage_v": self.nominal_voltage_v,
        }


@dataclass
class TariffPeriod:
    """Configurable time-of-day electricity tariff period (illustrative)."""

    name: str
    start_hour: float  # 0..24
    end_hour: float    # 0..24 (if <= start_hour, wraps midnight)
    rate_inr_per_kwh: float

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


@dataclass
class CampusConfig:
    """Top-level virtual campus configuration."""

    campus_name: str
    buildings: Dict[str, BuildingConfig] = field(default_factory=dict)
    tariff_periods: List[TariffPeriod] = field(default_factory=list)
    sampling_interval_sec: int = 10
    random_seed: int = 42

    def to_json(self) -> str:
        payload = {
            "campus_name": self.campus_name,
            "sampling_interval_sec": self.sampling_interval_sec,
            "random_seed": self.random_seed,
            "tariff_periods": [t.to_dict() for t in self.tariff_periods],
            "buildings": {bid: b.to_dict() for bid, b in self.buildings.items()},
        }
        return json.dumps(payload, indent=2)


def create_default_tariff_schedule() -> List[TariffPeriod]:
    """Return initial illustrative time-of-use tariff schedule (INR/kWh)."""
    return [
        TariffPeriod(name="Off-Peak Night", start_hour=0.0, end_hour=6.0, rate_inr_per_kwh=6.5),
        TariffPeriod(name="Morning Standard", start_hour=6.0, end_hour=10.0, rate_inr_per_kwh=8.0),
        TariffPeriod(name="Daytime Solar Window", start_hour=10.0, end_hour=17.0, rate_inr_per_kwh=8.0),
        TariffPeriod(name="Evening Peak", start_hour=17.0, end_hour=22.0, rate_inr_per_kwh=12.0),
        TariffPeriod(name="Late Night", start_hour=22.0, end_hour=24.0, rate_inr_per_kwh=7.0),
    ]


def create_default_campus_config(sampling_interval_sec: int = 10, random_seed: int = 42) -> CampusConfig:
    """Create the default 4-building virtual college campus configuration."""
    tw = TimeWindow.from_hours

    # 1. Academic Block: Classrooms, AC, Lighting, Computers, General loads (8:30 - 17:30 weekdays)
    academic_schedule = OperatingSchedule(
        weekday_windows=[tw(8.5, 17.5)],
        weekend_windows=[tw(9.5, 13.0)],  # minimal weekend classes
    )
    academic_appliances = [
        ApplianceConfig(
            appliance_id="acad_ac_1",
            name="Academic Lecture Hall AC Group",
            category="ac_system",
            building_id="academic_block",
            rated_power_kw=3.0,  # 2 x 1.5 kW units
            schedule=OperatingSchedule(weekday_windows=[tw(9.0, 17.0)], weekend_windows=[]),
            min_load_factor=0.55,
            max_load_factor=1.02,
            noise_std_pct=0.05,
            description="Classroom HVAC systems active during lecture hours",
        ),
        ApplianceConfig(
            appliance_id="acad_light_1",
            name="Academic Classroom Lighting",
            category="lighting",
            building_id="academic_block",
            rated_power_kw=1.6,  # 2 x 0.8 kW circuits
            schedule=OperatingSchedule(weekday_windows=[tw(8.5, 18.0)], weekend_windows=[tw(9.5, 13.0)]),
            min_load_factor=0.92,
            max_load_factor=1.02,
            noise_std_pct=0.02,
            description="Main classroom and corridor lighting circuits",
        ),
        ApplianceConfig(
            appliance_id="acad_comp_1",
            name="Faculty & Smartboard Computers",
            category="computers",
            building_id="academic_block",
            rated_power_kw=1.2,
            schedule=OperatingSchedule(weekday_windows=[tw(8.5, 17.5)], weekend_windows=[]),
            min_load_factor=0.60,
            max_load_factor=0.95,
            noise_std_pct=0.06,
            description="Projectors, smartboards, and staff workstations",
        ),
        ApplianceConfig(
            appliance_id="acad_gen_1",
            name="Academic Fans & General Loads",
            category="general_load",
            building_id="academic_block",
            rated_power_kw=0.9,
            schedule=OperatingSchedule(weekday_windows=[tw(8.5, 17.5)], weekend_windows=[tw(9.5, 13.0)]),
            min_load_factor=0.70,
            max_load_factor=1.00,
            noise_std_pct=0.05,
            description="Ceiling fans and general classroom outlets",
        ),
    ]
    academic_block = BuildingConfig(
        building_id="academic_block",
        name="Academic Block",
        building_type="academic",
        operating_schedule=academic_schedule,
        background_base_kw=0.45,
        background_noise_std_kw=0.06,
        appliances=academic_appliances,
        solar=SolarConfig(building_id="academic_block", capacity_kw=15.0, cloud_variability=0.14),
    )

    # 2. Computer Laboratory: Morning & Afternoon lab sessions (9:00-13:00, 14:00-18:00)
    lab_schedule = OperatingSchedule(
        weekday_windows=[tw(9.0, 13.0), tw(14.0, 18.0)],
        weekend_windows=[],
    )
    lab_appliances = [
        ApplianceConfig(
            appliance_id="lab_comp_1",
            name="Lab Workstation Cluster",
            category="computers",
            building_id="computer_lab",
            rated_power_kw=3.6,
            schedule=OperatingSchedule(weekday_windows=[tw(9.0, 13.0), tw(14.0, 18.0)], weekend_windows=[]),
            min_load_factor=0.65,
            max_load_factor=1.00,
            noise_std_pct=0.07,
            description="Desktop workstations for student lab sessions",
        ),
        ApplianceConfig(
            appliance_id="lab_equip_1",
            name="Specialized Lab Equipment",
            category="lab_equipment",
            building_id="computer_lab",
            rated_power_kw=2.0,
            schedule=OperatingSchedule(weekday_windows=[tw(9.5, 12.5), tw(14.5, 17.5)], weekend_windows=[]),
            min_load_factor=0.45,
            max_load_factor=1.05,
            noise_std_pct=0.09,
            description="Oscilloscopes, servers, and hardware test benches",
        ),
        ApplianceConfig(
            appliance_id="lab_ac_1",
            name="Computer Lab Precision AC",
            category="ac_system",
            building_id="computer_lab",
            rated_power_kw=3.0,
            schedule=OperatingSchedule(weekday_windows=[tw(8.75, 18.0)], weekend_windows=[]),
            min_load_factor=0.60,
            max_load_factor=1.02,
            noise_std_pct=0.05,
            description="Server and lab cooling HVAC",
        ),
        ApplianceConfig(
            appliance_id="lab_light_1",
            name="Computer Lab Lighting",
            category="lighting",
            building_id="computer_lab",
            rated_power_kw=0.8,
            schedule=OperatingSchedule(weekday_windows=[tw(9.0, 18.0)], weekend_windows=[]),
            min_load_factor=0.92,
            max_load_factor=1.02,
            noise_std_pct=0.02,
            description="Lab overhead LED lighting",
        ),
    ]
    computer_lab = BuildingConfig(
        building_id="computer_lab",
        name="Computer Laboratory",
        building_type="laboratory",
        operating_schedule=lab_schedule,
        background_base_kw=0.55,  # always-on network switches / UPS standby
        background_noise_std_kw=0.07,
        appliances=lab_appliances,
        solar=SolarConfig(building_id="computer_lab", capacity_kw=12.0, cloud_variability=0.14),
    )

    # 3. Library: Extended hours (8:00 - 22:00 weekdays, 9:00 - 20:00 weekends)
    library_schedule = OperatingSchedule(
        weekday_windows=[tw(8.0, 22.0)],
        weekend_windows=[tw(9.0, 20.0)],
    )
    library_appliances = [
        ApplianceConfig(
            appliance_id="lib_light_1",
            name="Library Reading Hall Lighting",
            category="lighting",
            building_id="library",
            rated_power_kw=1.6,
            schedule=OperatingSchedule(weekday_windows=[tw(8.0, 22.0)], weekend_windows=[tw(9.0, 20.0)]),
            min_load_factor=0.90,
            max_load_factor=1.02,
            noise_std_pct=0.02,
            description="Continuous reading hall and stack lighting",
        ),
        ApplianceConfig(
            appliance_id="lib_ac_1",
            name="Library HVAC System",
            category="ac_system",
            building_id="library",
            rated_power_kw=3.0,
            schedule=OperatingSchedule(weekday_windows=[tw(9.5, 21.0)], weekend_windows=[tw(10.0, 19.0)]),
            min_load_factor=0.55,
            max_load_factor=1.00,
            noise_std_pct=0.05,
            description="Central reading room air conditioning",
        ),
        ApplianceConfig(
            appliance_id="lib_comp_1",
            name="Digital Library Terminals",
            category="computers",
            building_id="library",
            rated_power_kw=1.0,
            schedule=OperatingSchedule(weekday_windows=[tw(8.5, 21.5)], weekend_windows=[tw(9.5, 19.5)]),
            min_load_factor=0.55,
            max_load_factor=0.95,
            noise_std_pct=0.06,
            description="Catalog kiosks and student study terminals",
        ),
    ]
    library = BuildingConfig(
        building_id="library",
        name="Library",
        building_type="library",
        operating_schedule=library_schedule,
        background_base_kw=0.35,
        background_noise_std_kw=0.05,
        appliances=library_appliances,
        solar=SolarConfig(building_id="library", capacity_kw=10.0, cloud_variability=0.14),
    )

    # 4. Hostel: Evening & nighttime residential consumption + scheduled water pumps
    hostel_schedule = OperatingSchedule(
        weekday_windows=[tw(5.5, 9.5), tw(17.5, 24.0), tw(0.0, 1.0)],
        weekend_windows=[tw(6.0, 24.0), tw(0.0, 1.5)],
    )
    hostel_appliances = [
        ApplianceConfig(
            appliance_id="hostel_light_1",
            name="Hostel Corridor & Room Lighting",
            category="lighting",
            building_id="hostel",
            rated_power_kw=1.6,
            schedule=OperatingSchedule(
                weekday_windows=[tw(5.5, 8.0), tw(18.0, 24.0), tw(0.0, 1.0)],
                weekend_windows=[tw(5.5, 8.0), tw(18.0, 24.0), tw(0.0, 1.5)],
            ),
            min_load_factor=0.75,
            max_load_factor=1.02,
            noise_std_pct=0.04,
            description="Residential room and corridor lighting",
        ),
        ApplianceConfig(
            appliance_id="hostel_fan_1",
            name="Hostel Ceiling Fans & General Loads",
            category="general_load",
            building_id="hostel",
            rated_power_kw=2.2,
            schedule=OperatingSchedule(
                weekday_windows=[tw(0.0, 8.5), tw(17.0, 24.0)],
                weekend_windows=[tw(0.0, 24.0)],
            ),
            min_load_factor=0.60,
            max_load_factor=0.98,
            noise_std_pct=0.06,
            description="Ceiling fans, chargers, and residential outlets",
        ),
        ApplianceConfig(
            appliance_id="hostel_pump_1",
            name="Hostel Overhead Water Pump",
            category="water_pump",
            building_id="hostel",
            rated_power_kw=1.0,
            schedule=OperatingSchedule(
                weekday_windows=[tw(6.0, 8.5), tw(18.0, 20.5)],
                weekend_windows=[tw(6.5, 9.5), tw(18.0, 21.0)],
                cycle_period_minutes=60,
                cycle_on_minutes=25,
            ),
            min_load_factor=0.94,
            max_load_factor=1.04,
            noise_std_pct=0.02,
            operating_duration_minutes=25,
            description="Overhead tank water pump with periodic duty cycles",
        ),
        ApplianceConfig(
            appliance_id="hostel_common_1",
            name="Hostel Common Area & Mess Loads",
            category="general_load",
            building_id="hostel",
            rated_power_kw=1.4,
            schedule=OperatingSchedule(
                weekday_windows=[tw(7.0, 9.5), tw(12.5, 14.0), tw(19.0, 22.5)],
                weekend_windows=[tw(7.5, 10.5), tw(12.5, 14.5), tw(19.0, 23.0)],
            ),
            min_load_factor=0.70,
            max_load_factor=1.00,
            noise_std_pct=0.05,
            description="Common room, water coolers, and dining area loads",
        ),
    ]
    hostel = BuildingConfig(
        building_id="hostel",
        name="Hostel",
        building_type="residential",
        operating_schedule=hostel_schedule,
        background_base_kw=0.50,
        background_noise_std_kw=0.08,
        appliances=hostel_appliances,
        solar=SolarConfig(building_id="hostel", capacity_kw=14.0, cloud_variability=0.14),
    )

    return CampusConfig(
        campus_name="Virtual College Campus",
        buildings={
            "academic_block": academic_block,
            "computer_lab": computer_lab,
            "library": library,
            "hostel": hostel,
        },
        tariff_periods=create_default_tariff_schedule(),
        sampling_interval_sec=sampling_interval_sec,
        random_seed=random_seed,
    )
