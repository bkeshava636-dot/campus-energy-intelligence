"""Aggregate building electricity meter engine."""

from __future__ import annotations

import numpy as np

from simulator.appliances import compute_energy_kwh


def compute_aggregate_meter(
    appliance_powers_kw: list[np.ndarray],
    background_power_kw: np.ndarray,
    sampling_interval_sec: int,
    nominal_voltage_v: float,
    rng: np.random.Generator,
) -> dict[str, np.ndarray]:
    """
    Compute the logical aggregate meter stream for a single building.

    Aggregate Building Power = Sum(Individual Appliance Power) + Background Power.
    Never derives appliance power from aggregate power.
    Includes optional synthetic voltage and current fields clearly labelled as simulated.
    """
    n = background_power_kw.shape[0]
    total_appliance = np.zeros(n, dtype=np.float64)
    for arr in appliance_powers_kw:
        total_appliance += arr

    aggregate_power_kw = np.round(total_appliance + background_power_kw, 4)
    aggregate_energy_kwh = compute_energy_kwh(aggregate_power_kw, sampling_interval_sec)

    # Optional synthetic 3-phase voltage (V) and derived current (A)
    simulated_voltage_v = np.round(
        rng.normal(loc=float(nominal_voltage_v), scale=2.5, size=n),
        2,
    )
    # 3-phase apparent power approximation with assumed power factor ~0.92
    denom = np.sqrt(3.0) * simulated_voltage_v * 0.92
    simulated_current_a = np.round(
        np.where(denom > 0, (aggregate_power_kw * 1000.0) / denom, 0.0),
        2,
    )

    return {
        "aggregate_power_kw": aggregate_power_kw,
        "aggregate_energy_kwh": aggregate_energy_kwh,
        "simulated_voltage_v": simulated_voltage_v,
        "simulated_current_a": simulated_current_a,
    }
