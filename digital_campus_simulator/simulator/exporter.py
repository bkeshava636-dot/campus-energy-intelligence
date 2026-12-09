"""Independent dataset export utilities enforcing strict ground-truth separation."""

from __future__ import annotations

from pathlib import Path
from typing import Dict, List
import pandas as pd

from simulator.config import CampusConfig
from simulator.engine import SimulationDatasets
from simulator.scenarios import ScenarioEvent


AGGREGATE_FORBIDDEN_COLUMNS = {
    "appliance_id",
    "appliance_category",
    "actual_power_kw",
    "actual_energy_kwh",
    "on_off_state",
}


def validate_aggregate_separation(df: pd.DataFrame) -> None:
    """Ensure aggregate meter dataset never contains appliance ground-truth columns."""
    overlap = AGGREGATE_FORBIDDEN_COLUMNS.intersection(set(df.columns))
    if overlap:
        raise ValueError(f"Ground-truth leakage detected in aggregate meter dataset: {sorted(overlap)}")


def export_scenario_metadata_csv(events: List[ScenarioEvent], path: str | Path) -> Path:
    """Export scenario metadata to CSV."""
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    rows = [ev.to_metadata_row() for ev in events]
    df = (
        pd.DataFrame(rows)
        if rows
        else pd.DataFrame(
            columns=[
                "scenario_id",
                "scenario_type",
                "building_id",
                "affected_appliance_id",
                "start_timestamp",
                "end_timestamp",
                "configuration_json",
                "data_source",
            ]
        )
    )
    df.to_csv(p, index=False)
    return p


def export_configuration_json(config: CampusConfig, path: str | Path) -> Path:
    """Export campus and appliance configuration to JSON."""
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(config.to_json(), encoding="utf-8")
    return p


def export_simulation_datasets(
    datasets: SimulationDatasets,
    config: CampusConfig,
    output_dir: str | Path,
) -> Dict[str, str]:
    """Export all independent datasets to separate CSV/JSON files."""
    out = Path(output_dir)
    out.mkdir(parents=True, exist_ok=True)

    validate_aggregate_separation(datasets.aggregate_meter)

    paths: Dict[str, str] = {}
    mapping = {
        "aggregate_meter": ("aggregate_meter_data.csv", datasets.aggregate_meter),
        "appliance_ground_truth": ("appliance_ground_truth.csv", datasets.appliance_ground_truth),
        "background_load": ("background_load_data.csv", datasets.background_load),
        "solar_generation": ("solar_generation_data.csv", datasets.solar_generation),
        "electricity_tariff": ("electricity_tariff_data.csv", datasets.electricity_tariff),
        "scenario_metadata": ("scenario_metadata.csv", datasets.scenario_metadata),
    }
    for key, (filename, df) in mapping.items():
        fp = out / filename
        df.to_csv(fp, index=False)
        paths[key] = str(fp)

    if not datasets.pump_telemetry.empty:
        fp = out / "pump_telemetry_data.csv"
        datasets.pump_telemetry.to_csv(fp, index=False)
        paths["pump_telemetry"] = str(fp)

    cfg_path = export_configuration_json(config, out / "appliance_configuration.json")
    paths["appliance_configuration"] = str(cfg_path)
    return paths
