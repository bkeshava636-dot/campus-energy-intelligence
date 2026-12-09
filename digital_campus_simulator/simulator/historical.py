"""Chunked vectorised historical synthetic data generator (30/45/60+ days)."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Callable, Dict, List, Optional
import numpy as np
import pandas as pd

from simulator.config import CampusConfig
from simulator.engine import SimulationDatasets, simulate_campus_window
from simulator.exporter import export_configuration_json, export_scenario_metadata_csv
from simulator.scenarios import ScenarioEvent


@dataclass
class HistoricalGenerationSummary:
    """Summary statistics and file paths produced by historical batch generation."""

    start_date: str
    days: int
    sampling_interval_sec: int
    total_timestamps: int
    buildings_included: List[str]
    random_seed: int
    output_dir: str
    row_counts: Dict[str, int]
    file_paths: Dict[str, str]


def generate_historical_datasets(
    config: CampusConfig,
    start_date: pd.Timestamp | str,
    days: int,
    sampling_interval_sec: int,
    output_dir: str | Path,
    events: Optional[List[ScenarioEvent]] = None,
    building_ids: Optional[List[str]] = None,
    random_seed: Optional[int] = None,
    chunk_timestamps: int = 86400,
    progress_callback: Optional[Callable[[float, str], None]] = None,
) -> HistoricalGenerationSummary:
    """
    Generate 30/45/60-day historical synthetic datasets using chunked vectorisation.

    Streams chunks directly to independent CSV files so even 60 days at 1-second resolution
    (5,184,000 timestamps) runs without exhausting RAM and preserves full requested resolution.
    """
    if not (1 <= int(sampling_interval_sec) <= 30):
        raise ValueError("sampling_interval_sec must be between 1 and 30 seconds.")
    if days < 1:
        raise ValueError("days must be >= 1.")

    seed = int(random_seed if random_seed is not None else config.random_seed)
    rng = np.random.Generator(np.random.PCG64(seed))
    ev_list = events or []
    selected_buildings = building_ids if building_ids is not None else list(config.buildings.keys())

    # Temporarily align config sampling interval without mutating caller's object
    orig_interval = config.sampling_interval_sec
    config.sampling_interval_sec = int(sampling_interval_sec)

    out_path = Path(output_dir)
    out_path.mkdir(parents=True, exist_ok=True)

    start_ts = pd.Timestamp(start_date)
    total_seconds = int(days) * 86400
    total_steps = total_seconds // int(sampling_interval_sec)

    files = {
        "aggregate_meter": out_path / "aggregate_meter_data.csv",
        "appliance_ground_truth": out_path / "appliance_ground_truth.csv",
        "background_load": out_path / "background_load_data.csv",
        "solar_generation": out_path / "solar_generation_data.csv",
        "electricity_tariff": out_path / "electricity_tariff_data.csv",
        "pump_telemetry": out_path / "pump_telemetry_data.csv",
    }
    for fp in files.values():
        if fp.exists():
            fp.unlink()

    row_counts: Dict[str, int] = {k: 0 for k in files}
    freq = f"{int(sampling_interval_sec)}s"

    try:
        processed = 0
        chunk_idx = 0
        while processed < total_steps:
            n_chunk = min(chunk_timestamps, total_steps - processed)
            chunk_start = start_ts + pd.Timedelta(seconds=processed * int(sampling_interval_sec))
            timestamps = pd.date_range(start=chunk_start, periods=n_chunk, freq=freq)

            ds: SimulationDatasets = simulate_campus_window(
                config=config,
                timestamps=timestamps,
                events=ev_list,
                rng=rng,
                building_ids=selected_buildings,
            )

            datasets_map = {
                "aggregate_meter": ds.aggregate_meter,
                "appliance_ground_truth": ds.appliance_ground_truth,
                "background_load": ds.background_load,
                "solar_generation": ds.solar_generation,
                "electricity_tariff": ds.electricity_tariff,
                "pump_telemetry": ds.pump_telemetry,
            }

            for key, df in datasets_map.items():
                if not df.empty:
                    write_header = row_counts[key] == 0
                    df.to_csv(files[key], mode="a", header=write_header, index=False)
                    row_counts[key] += len(df)

            processed += n_chunk
            chunk_idx += 1
            if progress_callback is not None:
                progress_callback(processed / total_steps, f"Generated {processed:,} / {total_steps:,} timestamps")
    finally:
        config.sampling_interval_sec = orig_interval

    # Export scenario metadata & appliance configuration independently
    scenario_path = export_scenario_metadata_csv(ev_list, out_path / "scenario_metadata.csv")
    config_path = export_configuration_json(config, out_path / "appliance_configuration.json")

    file_paths = {k: str(v) for k, v in files.items() if row_counts[k] > 0}
    file_paths["scenario_metadata"] = str(scenario_path)
    file_paths["appliance_configuration"] = str(config_path)
    row_counts["scenario_metadata"] = len(ev_list)

    return HistoricalGenerationSummary(
        start_date=start_ts.isoformat(),
        days=int(days),
        sampling_interval_sec=int(sampling_interval_sec),
        total_timestamps=total_steps,
        buildings_included=selected_buildings,
        random_seed=seed,
        output_dir=str(out_path),
        row_counts=row_counts,
        file_paths=file_paths,
    )
