"""
Solar Generation (pvlib) and Weather Forecast (Open-Meteo) integration.
Includes a deterministic clear-sky fallback when offline.
"""

from __future__ import annotations

from datetime import date
from typing import Dict, List

import httpx
import pandas as pd
import pvlib


DEFAULT_TARIFF_BY_HOUR = {
    h: (12.0 if 18 <= h <= 22 else 8.0) for h in range(24)
}


def compute_solar_profile_pvlib(
    target_date: date,
    latitude: float = 28.5459,
    longitude: float = 77.2732,
    peak_dc_kw: float = 15.0,
) -> pd.DataFrame:
    times = pd.date_range(
        f"{target_date.isoformat()} 00:00:00",
        periods=24,
        freq="1h",
        tz="Asia/Kolkata",
    )
    location = pvlib.location.Location(latitude, longitude, tz="Asia/Kolkata")
    clearsky = location.get_clearsky(times)
    ghi = clearsky["ghi"].to_numpy(dtype=float)
    # Scale clear-sky GHI (peak ~900-1000 W/m2) to rooftop array kW
    solar_kw = (ghi / 1000.0) * peak_dc_kw * 0.85
    return pd.DataFrame(
        {
            "hour_of_day": list(range(24)),
            "irradiance_wm2": ghi.round(2),
            "predicted_solar_kw": solar_kw.round(3),
            "tariff_inr_per_kwh": [DEFAULT_TARIFF_BY_HOUR[h] for h in range(24)],
        }
    )


def fetch_open_meteo_hourly(
    target_date: date,
    latitude: float = 28.5459,
    longitude: float = 77.2732,
) -> List[float]:
    url = "https://api.open-meteo.com/v1/forecast"
    params = {
        "latitude": latitude,
        "longitude": longitude,
        "hourly": "temperature_2m",
        "start_date": target_date.isoformat(),
        "end_date": target_date.isoformat(),
        "timezone": "Asia/Kolkata",
    }
    try:
        resp = httpx.get(url, params=params, timeout=5.0)
        resp.raise_for_status()
        temps = resp.json()["hourly"]["temperature_2m"]
        if len(temps) == 24:
            return [float(t) for t in temps]
    except Exception:
        pass
    # Fallback diurnal temperature curve (C)
    return [22.0 + 8.0 * max(0.0, 1.0 - abs(h - 14) / 10.0) for h in range(24)]


def build_solar_tariff_day(
    target_date: date,
    latitude: float = 28.5459,
    longitude: float = 77.2732,
    peak_dc_kw: float = 15.0,
) -> List[Dict[str, float]]:
    df = compute_solar_profile_pvlib(target_date, latitude, longitude, peak_dc_kw)
    temps = fetch_open_meteo_hourly(target_date, latitude, longitude)
    df["temp_c"] = [round(t, 1) for t in temps]
    return df.to_dict(orient="records")
