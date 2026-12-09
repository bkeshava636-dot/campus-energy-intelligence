"""Core Digital Campus Simulator engine (live/replay state & window simulation)."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Dict, List, Optional
import numpy as np
import pandas as pd

from simulator.appliances import compute_energy_kwh, simulate_appliance_power
from simulator.background_load import simulate_background_load
from simulator.config import CampusConfig
from simulator.meter import compute_aggregate_meter
from simulator.scenarios import (
    ScenarioEvent,
    apply_appliance_scenarios,
    apply_background_scenarios,
    generate_pump_telemetry,
    get_weekend_override_mask,
)
from simulator.schedules import compute_time_features, evaluate_schedule
from simulator.solar import simulate_solar_generation
from simulator.tariff import simulate_tariff_series


@dataclass
class SimulationDatasets:
    """Container of strictly separated synthetic datasets."""

    aggregate_meter: pd.DataFrame
    appliance_ground_truth: pd.DataFrame
    background_load: pd.DataFrame
    solar_generation: pd.DataFrame
    electricity_tariff: pd.DataFrame
    scenario_metadata: pd.DataFrame
    pump_telemetry: pd.DataFrame = field(
        default_factory=lambda: pd.DataFrame(
            columns=[
                "timestamp",
                "building_id",
                "appliance_id",
                "simulated_water_flow_lpm",
                "simulated_tank_level_pct",
                "data_source",
            ]
        )
    )


def simulate_campus_window(
    config: CampusConfig,
    timestamps: pd.DatetimeIndex,
    events: List[ScenarioEvent],
    rng: np.random.Generator,
    building_ids: Optional[List[str]] = None,
) -> SimulationDatasets:
    """
    Simulate all selected buildings over `timestamps` with strict ground-truth separation.

    Order of operations per building:
    1. Evaluate schedules & scenarios -> individual appliance ON/OFF and power (Ground Truth).
    2. Generate independent background/unknown load.
    3. Compute aggregate building meter = sum(appliance powers) + background power.
    4. Generate independent solar generation and tariff series.
    """
    if not (1 <= int(config.sampling_interval_sec) <= 30):
        raise ValueError("sampling_interval_sec must be between 1 and 30 seconds.")

    selected_ids = building_ids if building_ids is not None else list(config.buildings.keys())
    minute_of_day, is_weekend = compute_time_features(timestamps)
    dt_sec = int(config.sampling_interval_sec)

    agg_frames: List[pd.DataFrame] = []
    gt_frames: List[pd.DataFrame] = []
    bg_frames: List[pd.DataFrame] = []
    solar_frames: List[pd.DataFrame] = []
    telemetry_frames: List[pd.DataFrame] = []

    for bid in selected_ids:
        if bid not in config.buildings:
            raise KeyError(f"Unknown building_id: {bid}")
        building = config.buildings[bid]

        # Weekend scenario override (Scenario F)
        weekend_override = get_weekend_override_mask(timestamps, bid, events)
        effective_weekend = is_weekend | weekend_override

        appliance_powers: List[np.ndarray] = []

        for app in building.appliances:
            base_on = evaluate_schedule(
                app.schedule,
                minute_of_day,
                effective_weekend,
            )
            mod_on, intensity_mult = apply_appliance_scenarios(
                timestamps=timestamps,
                building_id=bid,
                appliance_id=app.appliance_id,
                appliance_category=app.category,
                on_mask=base_on,
                events=events,
            )
            effective_on = mod_on & bool(app.enabled)
            power_kw = simulate_appliance_power(
                appliance=app,
                on_mask=effective_on,
                minute_of_day=minute_of_day,
                rng=rng,
                intensity_multiplier=intensity_mult,
            )
            energy_kwh = compute_energy_kwh(power_kw, dt_sec)
            appliance_powers.append(power_kw)

            gt_frames.append(
                pd.DataFrame(
                    {
                        "timestamp": timestamps,
                        "building_id": bid,
                        "appliance_id": app.appliance_id,
                        "appliance_category": app.category,
                        "actual_power_kw": power_kw,
                        "actual_energy_kwh": energy_kwh,
                        "on_off_state": effective_on.astype(bool),
                        "data_source": "synthetic_ground_truth",
                    }
                )
            )

            # Optional synthetic pump telemetry for Scenario C
            if app.category == "water_pump" and any(
                ev.building_id == bid
                and ev.scenario_type == "long_pump_operation"
                and ev.include_pump_telemetry
                for ev in events
            ):
                telemetry_frames.append(
                    generate_pump_telemetry(
                        timestamps=timestamps,
                        building_id=bid,
                        appliance_id=app.appliance_id,
                        pump_on_mask=mod_on,
                        events=events,
                        rng=rng,
                    )
                )

        # Background / unknown load
        bg_mult = apply_background_scenarios(timestamps, bid, events)
        bg_power_kw = simulate_background_load(
            building=building,
            minute_of_day=minute_of_day,
            rng=rng,
            override_multiplier=bg_mult,
        )
        bg_energy_kwh = compute_energy_kwh(bg_power_kw, dt_sec)
        bg_frames.append(
            pd.DataFrame(
                {
                    "timestamp": timestamps,
                    "building_id": bid,
                    "background_power_kw": bg_power_kw,
                    "background_energy_kwh": bg_energy_kwh,
                    "data_source": "synthetic",
                }
            )
        )

        # Aggregate meter (strictly derived from actual appliance + background loads)
        meter = compute_aggregate_meter(
            appliance_powers_kw=appliance_powers,
            background_power_kw=bg_power_kw,
            sampling_interval_sec=dt_sec,
            nominal_voltage_v=building.nominal_voltage_v,
            rng=rng,
        )
        agg_frames.append(
            pd.DataFrame(
                {
                    "timestamp": timestamps,
                    "building_id": bid,
                    "aggregate_power_kw": meter["aggregate_power_kw"],
                    "aggregate_energy_kwh": meter["aggregate_energy_kwh"],
                    "simulated_voltage_v": meter["simulated_voltage_v"],
                    "simulated_current_a": meter["simulated_current_a"],
                    "data_source": "synthetic",
                }
            )
        )

        # Independent Solar Generation
        if building.solar is not None:
            solar_frames.append(
                simulate_solar_generation(
                    solar_cfg=building.solar,
                    timestamps=timestamps,
                    sampling_interval_sec=dt_sec,
                    rng=rng,
                )
            )

    tariff_df = simulate_tariff_series(config.tariff_periods, timestamps)
    scenario_rows = [ev.to_metadata_row() for ev in events]
    scenario_df = (
        pd.DataFrame(scenario_rows)
        if scenario_rows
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

    return SimulationDatasets(
        aggregate_meter=pd.concat(agg_frames, ignore_index=True) if agg_frames else pd.DataFrame(),
        appliance_ground_truth=pd.concat(gt_frames, ignore_index=True) if gt_frames else pd.DataFrame(),
        background_load=pd.concat(bg_frames, ignore_index=True) if bg_frames else pd.DataFrame(),
        solar_generation=pd.concat(solar_frames, ignore_index=True) if solar_frames else pd.DataFrame(),
        electricity_tariff=tariff_df,
        scenario_metadata=scenario_df,
        pump_telemetry=pd.concat(telemetry_frames, ignore_index=True) if telemetry_frames else pd.DataFrame(
            columns=[
                "timestamp",
                "building_id",
                "appliance_id",
                "simulated_water_flow_lpm",
                "simulated_tank_level_pct",
                "data_source",
            ]
        ),
    )


class DigitalCampusSimulator:
    """Stateful live/replay simulator supporting start, pause, resume, reset, and step."""

    def __init__(
        self,
        config: CampusConfig,
        start_time: Optional[pd.Timestamp] = None,
        max_history_steps: int = 1000,
    ) -> None:
        self.config = config
        self.start_time = pd.Timestamp(start_time) if start_time is not None else pd.Timestamp("2026-01-05 08:00:00")
        self.current_time: pd.Timestamp = self.start_time
        self.max_history_steps = max_history_steps
        self.events: List[ScenarioEvent] = []
        self.status: str = "stopped"  # stopped | running | paused
        self.rng = np.random.Generator(np.random.PCG64(self.config.random_seed))
        self.history: Optional[SimulationDatasets] = None

    def start(self) -> None:
        self.status = "running"

    def pause(self) -> None:
        if self.status == "running":
            self.status = "paused"

    def resume(self) -> None:
        if self.status == "paused":
            self.status = "running"

    def reset(self, start_time: Optional[pd.Timestamp] = None) -> None:
        if start_time is not None:
            self.start_time = pd.Timestamp(start_time)
        self.current_time = self.start_time
        self.status = "stopped"
        self.rng = np.random.Generator(np.random.PCG64(self.config.random_seed))
        self.history = None

    def add_scenario(self, event: ScenarioEvent) -> None:
        self.events.append(event)

    def clear_scenarios(self) -> None:
        self.events.clear()

    def advance_time(self, n_steps: int = 1) -> SimulationDatasets:
        """Advance simulation clock by `n_steps` * `sampling_interval_sec` and append results."""
        if n_steps < 1:
            raise ValueError("n_steps must be >= 1")

        freq = f"{int(self.config.sampling_interval_sec)}s"
        timestamps = pd.date_range(start=self.current_time, periods=n_steps, freq=freq)
        batch = simulate_campus_window(
            config=self.config,
            timestamps=timestamps,
            events=self.events,
            rng=self.rng,
        )
        self.current_time = timestamps[-1] + pd.Timedelta(seconds=int(self.config.sampling_interval_sec))

        if self.history is None:
            self.history = batch
        else:
            self.history = SimulationDatasets(
                aggregate_meter=self._append_trimmed(self.history.aggregate_meter, batch.aggregate_meter, len(self.config.buildings)),
                appliance_ground_truth=self._append_trimmed(
                    self.history.appliance_ground_truth,
                    batch.appliance_ground_truth,
                    sum(len(b.appliances) for b in self.config.buildings.values()),
                ),
                background_load=self._append_trimmed(self.history.background_load, batch.background_load, len(self.config.buildings)),
                solar_generation=self._append_trimmed(self.history.solar_generation, batch.solar_generation, len(self.config.buildings)),
                electricity_tariff=self._append_trimmed(self.history.electricity_tariff, batch.electricity_tariff, 1),
                scenario_metadata=batch.scenario_metadata,
                pump_telemetry=self._append_trimmed(self.history.pump_telemetry, batch.pump_telemetry, 1),
            )
        return batch

    def _append_trimmed(self, existing: pd.DataFrame, new: pd.DataFrame, mult: int) -> pd.DataFrame:
        if existing.empty:
            combined = new
        elif new.empty:
            combined = existing
        else:
            combined = pd.concat([existing, new], ignore_index=True)
        max_rows = max(self.max_history_steps * max(mult, 1), 100)
        if len(combined) > max_rows:
            combined = combined.iloc[-max_rows:].reset_index(drop=True)
        return combined
