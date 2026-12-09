"""Scenario simulation engine (Scenarios A through F + optional pump telemetry)."""

from __future__ import annotations

from dataclasses import dataclass, asdict
from typing import Any, Dict, List, Optional
import json
import numpy as np
import pandas as pd


@dataclass
class ScenarioEvent:
    """Configurable scenario event injected into the simulation."""

    scenario_id: str
    scenario_type: str
    building_id: str
    start_timestamp: pd.Timestamp
    end_timestamp: pd.Timestamp
    affected_appliance_id: Optional[str] = None
    intensity: float = 1.0
    include_pump_telemetry: bool = False
    notes: str = ""

    def to_metadata_row(self) -> Dict[str, Any]:
        return {
            "scenario_id": self.scenario_id,
            "scenario_type": self.scenario_type,
            "building_id": self.building_id,
            "affected_appliance_id": self.affected_appliance_id or "",
            "start_timestamp": self.start_timestamp.isoformat(),
            "end_timestamp": self.end_timestamp.isoformat(),
            "configuration_json": json.dumps(
                {
                    "intensity": self.intensity,
                    "include_pump_telemetry": self.include_pump_telemetry,
                    "notes": self.notes,
                }
            ),
            "data_source": "synthetic",
        }


def apply_appliance_scenarios(
    timestamps: pd.DatetimeIndex,
    building_id: str,
    appliance_id: str,
    appliance_category: str,
    on_mask: np.ndarray,
    events: List[ScenarioEvent],
) -> tuple[np.ndarray, np.ndarray]:
    """
    Modify appliance ON/OFF mask and intensity multiplier based on active scenarios.

    Returns (modified_on_mask, intensity_multiplier).
    """
    n = len(timestamps)
    modified_on = on_mask.copy()
    intensity_mult = np.ones(n, dtype=np.float64)

    for ev in events:
        if ev.building_id != building_id or ev.scenario_type == "normal_operation":
            continue

        in_event = (timestamps >= ev.start_timestamp) & (timestamps < ev.end_timestamp)
        if not np.any(in_event):
            continue

        applies_to_appliance = (
            ev.affected_appliance_id == appliance_id
            or (ev.affected_appliance_id is None and _category_matches_scenario(ev.scenario_type, appliance_category))
        )
        if not applies_to_appliance:
            continue

        if ev.scenario_type in ("ac_after_hours", "long_pump_operation"):
            modified_on |= in_event
            if ev.intensity != 1.0:
                intensity_mult = np.where(in_event, intensity_mult * ev.intensity, intensity_mult)
        elif ev.scenario_type == "increased_lab_activity":
            modified_on |= in_event
            mult = ev.intensity if ev.intensity != 1.0 else 1.35
            intensity_mult = np.where(in_event, intensity_mult * mult, intensity_mult)
        elif ev.scenario_type == "unexpected_overnight":
            if ev.affected_appliance_id == appliance_id:
                modified_on |= in_event
                intensity_mult = np.where(in_event, intensity_mult * max(ev.intensity, 1.0), intensity_mult)

    return modified_on, intensity_mult


def _category_matches_scenario(scenario_type: str, category: str) -> bool:
    if scenario_type == "ac_after_hours":
        return category == "ac_system"
    if scenario_type == "long_pump_operation":
        return category == "water_pump"
    if scenario_type == "increased_lab_activity":
        return category in ("lab_equipment", "computers")
    return False


def apply_background_scenarios(
    timestamps: pd.DatetimeIndex,
    building_id: str,
    events: List[ScenarioEvent],
) -> np.ndarray:
    """Return background load multiplier array for a building."""
    n = len(timestamps)
    mult = np.ones(n, dtype=np.float64)
    for ev in events:
        if ev.building_id != building_id:
            continue
        if ev.scenario_type == "unexpected_overnight" and ev.affected_appliance_id is None:
            in_event = (timestamps >= ev.start_timestamp) & (timestamps < ev.end_timestamp)
            factor = ev.intensity if ev.intensity > 1.0 else 2.2
            mult = np.where(in_event, mult * factor, mult)
    return mult


def get_weekend_override_mask(
    timestamps: pd.DatetimeIndex,
    building_id: str,
    events: List[ScenarioEvent],
) -> np.ndarray:
    """Return boolean mask where Scenario F (weekend_operation) forces weekend schedules."""
    mask = np.zeros(len(timestamps), dtype=bool)
    for ev in events:
        if ev.building_id == building_id and ev.scenario_type == "weekend_operation":
            mask |= (timestamps >= ev.start_timestamp) & (timestamps < ev.end_timestamp)
    return mask


def generate_pump_telemetry(
    timestamps: pd.DatetimeIndex,
    building_id: str,
    appliance_id: str,
    pump_on_mask: np.ndarray,
    events: List[ScenarioEvent],
    rng: np.random.Generator,
) -> pd.DataFrame:
    """
    Generate optional separate synthetic water-flow and tank-level telemetry.

    Clearly labelled as synthetic supporting telemetry (never inferred from aggregate power alone).
    """
    n = len(timestamps)
    flow_lpm = np.where(pump_on_mask, rng.normal(85.0, 4.0, size=n), 0.0)
    tank_level_pct = np.clip(62.0 + 10.0 * np.sin(np.arange(n) / 120.0) + rng.normal(0.0, 0.8, size=n), 15.0, 98.0)

    for ev in events:
        if (
            ev.building_id == building_id
            and ev.scenario_type == "long_pump_operation"
            and ev.include_pump_telemetry
            and (ev.affected_appliance_id is None or ev.affected_appliance_id == appliance_id)
        ):
            in_event = (timestamps >= ev.start_timestamp) & (timestamps < ev.end_timestamp)
            # Simulate low water flow during anomalous long pump run (e.g., dry-run condition)
            flow_lpm = np.where(in_event & pump_on_mask, rng.uniform(0.5, 4.0, size=n), flow_lpm)
            tank_level_pct = np.where(in_event, rng.uniform(8.0, 14.0, size=n), tank_level_pct)

    return pd.DataFrame(
        {
            "timestamp": timestamps,
            "building_id": building_id,
            "appliance_id": appliance_id,
            "simulated_water_flow_lpm": np.round(np.clip(flow_lpm, 0.0, None), 2),
            "simulated_tank_level_pct": np.round(tank_level_pct, 2),
            "data_source": "synthetic_telemetry",
        }
    )
