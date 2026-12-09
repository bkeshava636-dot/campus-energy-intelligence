"""Vectorised operating schedule engine for buildings and appliances."""

from __future__ import annotations

from typing import Iterable
import numpy as np
import pandas as pd

from simulator.config import OperatingSchedule, TimeWindow


def compute_time_features(timestamps: pd.DatetimeIndex) -> tuple[np.ndarray, np.ndarray]:
    """Return (minute_of_day float array [0, 1440), is_weekend bool array)."""
    minute_of_day = (
        timestamps.hour.to_numpy(dtype=np.float64) * 60.0
        + timestamps.minute.to_numpy(dtype=np.float64)
        + timestamps.second.to_numpy(dtype=np.float64) / 60.0
    )
    is_weekend = timestamps.day_of_week.to_numpy() >= 5
    return minute_of_day, is_weekend


def _match_windows(minute_of_day: np.ndarray, windows: Iterable[TimeWindow]) -> np.ndarray:
    """Evaluate whether each minute_of_day falls inside any TimeWindow."""
    active = np.zeros(minute_of_day.shape[0], dtype=bool)
    for w in windows:
        start = float(w.start_minute)
        end = float(w.end_minute)
        if end == 0.0:
            end = 1440.0
        if end > start:
            active |= (minute_of_day >= start) & (minute_of_day < end)
        elif end < start:
            # Wraps past midnight
            active |= (minute_of_day >= start) | (minute_of_day < end)
        else:
            # start == end -> 24h continuous if both 0, else empty
            if start == 0.0:
                active |= True
    return active


def evaluate_schedule(
    schedule: OperatingSchedule,
    minute_of_day: np.ndarray,
    is_weekend: np.ndarray,
    force_weekend_mode: bool = False,
) -> np.ndarray:
    """Return boolean mask of scheduled ON state for each timestamp."""
    weekday_mask = _match_windows(minute_of_day, schedule.weekday_windows)
    weekend_mask = _match_windows(minute_of_day, schedule.weekend_windows)

    if force_weekend_mode:
        in_window = weekend_mask
    else:
        in_window = np.where(is_weekend, weekend_mask, weekday_mask)

    if (
        schedule.cycle_period_minutes is not None
        and schedule.cycle_on_minutes is not None
        and schedule.cycle_period_minutes > 0
    ):
        period = float(schedule.cycle_period_minutes)
        on_dur = float(schedule.cycle_on_minutes)
        cycle_pos = np.mod(minute_of_day, period)
        in_cycle = cycle_pos < on_dur
        in_window = in_window & in_cycle

    return in_window
