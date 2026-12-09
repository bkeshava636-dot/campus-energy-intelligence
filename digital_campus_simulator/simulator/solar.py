"""Synthetic rooftop solar PV generation engine."""

from __future__ import annotations

import numpy as np
import pandas as pd

from simulator.appliances import compute_energy_kwh
from simulator.config import SolarConfig


def simulate_solar_generation(
    solar_cfg: SolarConfig,
    timestamps: pd.DatetimeIndex,
    sampling_interval_sec: int,
    rng: np.random.Generator,
) -> pd.DataFrame:
    """
    Simulate rooftop solar generation for a single building.

    - Zero output outside [sunrise_hour, sunset_hour].
    - Smooth bell curve peaking around solar noon.
    - Weather/cloud variation bounded so output never exceeds configured capacity_kw.
    """
    n = len(timestamps)
    if n == 0:
        return pd.DataFrame(
            columns=[
                "timestamp",
                "building_id",
                "solar_capacity_kw",
                "solar_availability",
                "solar_power_kw",
                "solar_energy_kwh",
                "data_source",
            ]
        )

    if not solar_cfg.enabled or solar_cfg.capacity_kw <= 0.0:
        zeros = np.zeros(n, dtype=np.float64)
        return pd.DataFrame(
            {
                "timestamp": timestamps,
                "building_id": solar_cfg.building_id,
                "solar_capacity_kw": float(solar_cfg.capacity_kw),
                "solar_availability": zeros,
                "solar_power_kw": zeros,
                "solar_energy_kwh": zeros,
                "data_source": "synthetic",
            }
        )

    hours = (
        timestamps.hour.to_numpy(dtype=np.float64)
        + timestamps.minute.to_numpy(dtype=np.float64) / 60.0
        + timestamps.second.to_numpy(dtype=np.float64) / 3600.0
    )

    sunrise = float(solar_cfg.sunrise_hour)
    sunset = float(solar_cfg.sunset_hour)
    daylight_span = max(sunset - sunrise, 1.0)

    daylight_mask = (hours >= sunrise) & (hours <= sunset)
    phase = np.where(daylight_mask, (hours - sunrise) / daylight_span * np.pi, 0.0)
    clear_sky_avail = np.where(daylight_mask, np.sin(phase) ** 1.35, 0.0)

    # Smooth slowly-varying cloud factor + small step noise
    cloud_var = float(solar_cfg.cloud_variability)
    if cloud_var > 0:
        # Day-level + intra-day smooth cloud wave
        day_index = timestamps.day_of_year.to_numpy(dtype=np.float64)
        cloud_wave = 1.0 - cloud_var * (0.5 + 0.5 * np.sin(hours * 1.1 + day_index * 2.3))
        cloud_noise = rng.normal(loc=1.0, scale=cloud_var * 0.25, size=n)
        weather_factor = np.clip(cloud_wave * cloud_noise, 0.15, 1.0)
    else:
        weather_factor = np.ones(n, dtype=np.float64)

    availability = np.clip(clear_sky_avail * weather_factor * float(solar_cfg.peak_efficiency), 0.0, 1.0)
    availability = np.where(daylight_mask, availability, 0.0)

    solar_power_kw = np.clip(
        availability * float(solar_cfg.capacity_kw),
        0.0,
        float(solar_cfg.capacity_kw),
    )
    solar_power_kw = np.round(solar_power_kw, 4)
    solar_energy_kwh = compute_energy_kwh(solar_power_kw, sampling_interval_sec)

    return pd.DataFrame(
        {
            "timestamp": timestamps,
            "building_id": solar_cfg.building_id,
            "solar_capacity_kw": float(solar_cfg.capacity_kw),
            "solar_availability": np.round(availability, 4),
            "solar_power_kw": solar_power_kw,
            "solar_energy_kwh": solar_energy_kwh,
            "data_source": "synthetic",
        }
    )
