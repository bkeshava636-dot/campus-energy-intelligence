"""Configurable time-based electricity tariff simulation engine."""

from __future__ import annotations

from typing import List
import numpy as np
import pandas as pd

from simulator.config import TariffPeriod


def simulate_tariff_series(
    tariff_periods: List[TariffPeriod],
    timestamps: pd.DatetimeIndex,
) -> pd.DataFrame:
    """
    Generate timestamp-aligned illustrative electricity tariff data (INR/kWh).

    Independent of aggregate meter and ground-truth datasets.
    """
    n = len(timestamps)
    if n == 0:
        return pd.DataFrame(
            columns=["timestamp", "tariff_period", "tariff_inr_per_kwh", "is_illustrative", "data_source"]
        )

    hours = (
        timestamps.hour.to_numpy(dtype=np.float64)
        + timestamps.minute.to_numpy(dtype=np.float64) / 60.0
        + timestamps.second.to_numpy(dtype=np.float64) / 3600.0
    )

    period_names = np.full(n, "Standard", dtype=object)
    rates = np.full(n, 8.0, dtype=np.float64)

    for tp in tariff_periods:
        s = float(tp.start_hour)
        e = float(tp.end_hour)
        if e > s:
            mask = (hours >= s) & (hours < e)
        elif e < s:
            mask = (hours >= s) | (hours < e)
        else:
            mask = np.ones(n, dtype=bool)
        period_names = np.where(mask, tp.name, period_names)
        rates = np.where(mask, float(tp.rate_inr_per_kwh), rates)

    return pd.DataFrame(
        {
            "timestamp": timestamps,
            "tariff_period": period_names,
            "tariff_inr_per_kwh": np.round(rates, 2),
            "is_illustrative": True,
            "data_source": "synthetic",
        }
    )
