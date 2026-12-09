"""Background / unknown residual electrical load generator."""

from __future__ import annotations

import numpy as np

from simulator.config import BuildingConfig


def simulate_background_load(
    building: BuildingConfig,
    minute_of_day: np.ndarray,
    rng: np.random.Generator,
    override_multiplier: np.ndarray | None = None,
) -> np.ndarray:
    """
    Generate independent background/unknown electrical load (kW) for a building.

    Always active (standby/unmetered loads) with mild diurnal drift and stochastic noise.
    """
    n = minute_of_day.shape[0]
    if n == 0:
        return np.zeros(0, dtype=np.float64)

    diurnal = 1.0 + 0.12 * np.sin((minute_of_day - 420.0) / 1440.0 * 2.0 * np.pi)
    base = float(building.background_base_kw) * diurnal
    if override_multiplier is not None:
        base = base * override_multiplier

    noise = rng.normal(loc=0.0, scale=float(building.background_noise_std_kw), size=n)
    power_kw = np.clip(base + noise, 0.05, None)
    return np.round(power_kw, 4)
