"""Modular appliance consumption simulation engine."""

from __future__ import annotations

import numpy as np

from simulator.config import ApplianceConfig


def simulate_appliance_power(
    appliance: ApplianceConfig,
    on_mask: np.ndarray,
    minute_of_day: np.ndarray,
    rng: np.random.Generator,
    intensity_multiplier: np.ndarray | None = None,
) -> np.ndarray:
    """
    Simulate realistic appliance active power (kW) for each timestamp.

    - Supports category-specific realistic load shapes (compressor cycling for ACs,
      stable draw for lighting, sharp duty-cycle for pumps, variable intensity for labs,
      utilization curve for computers, moderate variation for general loads).
    - Adds stochastic noise via the provided reproducible `rng`.
    - Returns 0.0 kW wherever `on_mask` is False.
    """
    n = on_mask.shape[0]
    if not appliance.enabled or n == 0:
        return np.zeros(n, dtype=np.float64)

    rated = float(appliance.rated_power_kw)
    min_f = float(appliance.min_load_factor)
    max_f = float(appliance.max_load_factor)
    noise_std = float(appliance.noise_std_pct)

    cat = appliance.category
    # Deterministic diurnal modulation + category-specific dynamics
    if cat == "ac_system":
        # Gradual thermal/compressor modulation peaking in afternoon (~14:30)
        thermal_wave = 0.5 + 0.5 * np.sin((minute_of_day - 540.0) / 1440.0 * 2.0 * np.pi)
        compressor_cycle = 0.85 + 0.15 * np.sin(minute_of_day * (2.0 * np.pi / 22.0))
        base_factor = min_f + (max_f - min_f) * np.clip(0.65 * thermal_wave + 0.35 * compressor_cycle, 0.0, 1.0)
    elif cat == "lighting":
        # Stable draw while active
        base_factor = np.full(n, 0.5 * (min_f + max_f), dtype=np.float64)
    elif cat == "water_pump":
        # Near-rated draw with slight startup/head variation
        base_factor = np.full(n, 0.98 * max_f, dtype=np.float64)
    elif cat == "lab_equipment":
        # Variable activity bursts
        burst_wave = 0.5 + 0.5 * np.sin(minute_of_day * (2.0 * np.pi / 35.0))
        base_factor = min_f + (max_f - min_f) * burst_wave
    elif cat == "computers":
        # Utilization curve higher during core hours
        util_wave = 0.55 + 0.45 * np.sin((minute_of_day - 480.0) / 720.0 * np.pi)
        util_wave = np.clip(util_wave, 0.0, 1.0)
        base_factor = min_f + (max_f - min_f) * util_wave
    else:
        # general_load
        mod = 0.5 + 0.5 * np.cos(minute_of_day * (2.0 * np.pi / 90.0))
        base_factor = min_f + (max_f - min_f) * mod

    if intensity_multiplier is not None:
        base_factor = base_factor * intensity_multiplier

    noise = rng.normal(loc=1.0, scale=noise_std, size=n)
    power_kw = np.where(on_mask, rated * base_factor * noise, 0.0)
    power_kw = np.clip(power_kw, 0.0, None)
    return np.round(power_kw, 4)


def compute_energy_kwh(power_kw: np.ndarray, sampling_interval_sec: int) -> np.ndarray:
    """Compute interval energy in kWh: Power (kW) * Time (seconds) / 3600."""
    return np.round(power_kw * (float(sampling_interval_sec) / 3600.0), 6)
