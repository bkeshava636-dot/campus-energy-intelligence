"""
Next-Day Demand Forecasting Models:
1. SeasonalNaiveModel (baseline: same hour 7 days ago, or 24h ago)
2. RandomForestForecastModel
3. LightGbmForecastModel (recommended advanced model)

Always evaluates on chronological held-out later days.
"""

from __future__ import annotations

from typing import Dict, Tuple

import lightgbm as lgb
import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestRegressor

from ml.evaluation.metrics import evaluate_forecast

FEATURE_COLS = [
    "hour_of_day",
    "day_of_week",
    "is_weekend",
    "is_holiday",
    "temp_c",
    "lag_24h",
    "lag_168h",
    "rolling_24h_mean",
]


def prepare_hourly_features(hourly_df: pd.DataFrame) -> pd.DataFrame:
    df = hourly_df.copy().sort_values("ts").reset_index(drop=True)
    df["ts"] = pd.to_datetime(df["ts"])
    df["hour_of_day"] = df["ts"].dt.hour
    df["day_of_week"] = df["ts"].dt.day_of_week
    df["is_weekend"] = (df["day_of_week"] >= 5).astype(int)
    if "is_holiday" not in df.columns:
        df["is_holiday"] = 0
    if "temp_c" not in df.columns:
        df["temp_c"] = 26.0
    df["lag_24h"] = df["kwh"].shift(24).bfill()
    df["lag_168h"] = df["kwh"].shift(168).fillna(df["lag_24h"])
    df["rolling_24h_mean"] = df["kwh"].rolling(24, min_periods=1).mean().shift(1).bfill()
    return df


def train_and_evaluate_forecasters(
    hourly_df: pd.DataFrame,
    test_hours: int = 24 * 7,
) -> Tuple[Dict[str, np.ndarray], Dict[str, Dict[str, float]], pd.DataFrame]:
    df = prepare_hourly_features(hourly_df)
    split_idx = max(24, len(df) - test_hours)
    train_df = df.iloc[:split_idx]
    test_df = df.iloc[split_idx:].copy()

    x_train, y_train = train_df[FEATURE_COLS], train_df["kwh"].to_numpy()
    x_test, y_test = test_df[FEATURE_COLS], test_df["kwh"].to_numpy()

    # 1. Seasonal Naive
    naive_pred = test_df["lag_168h"].to_numpy()

    # 2. Random Forest
    rf = RandomForestRegressor(n_estimators=100, random_state=42, n_jobs=-1)
    rf.fit(x_train, y_train)
    rf_pred = rf.predict(x_test)

    # 3. LightGBM
    gbm = lgb.LGBMRegressor(n_estimators=150, learning_rate=0.05, random_state=42, verbose=-1)
    gbm.fit(x_train, y_train)
    gbm_pred = gbm.predict(x_test)

    preds = {
        "seasonal_naive": np.clip(naive_pred, 0.0, None),
        "random_forest": np.clip(rf_pred, 0.0, None),
        "lightgbm": np.clip(gbm_pred, 0.0, None),
    }
    metrics = {name: evaluate_forecast(y_test, p) for name, p in preds.items()}
    return preds, metrics, test_df


def predict_next_day_24h(
    hourly_df: pd.DataFrame,
    next_day_temps_c: list[float] | None = None,
    is_holiday: bool = False,
) -> pd.DataFrame:
    """
    Fits LightGBM, Random Forest, and Seasonal Naive on all available hourly history
    and produces a 24-hour next-day demand forecast.
    """
    df = prepare_hourly_features(hourly_df)
    x_all, y_all = df[FEATURE_COLS], df["kwh"].to_numpy()

    rf = RandomForestRegressor(n_estimators=100, random_state=42, n_jobs=-1)
    rf.fit(x_all, y_all)
    gbm = lgb.LGBMRegressor(n_estimators=150, learning_rate=0.05, random_state=42, verbose=-1)
    gbm.fit(x_all, y_all)

    last_ts = pd.to_datetime(df["ts"].iloc[-1])
    next_start = (last_ts + pd.Timedelta(hours=1)).floor("h")
    future_ts = pd.date_range(next_start, periods=24, freq="1h")

    recent_24 = df["kwh"].iloc[-24:].to_numpy()
    if len(recent_24) < 24:
        recent_24 = np.pad(recent_24, (24 - len(recent_24), 0), mode="edge")
    recent_168 = df["kwh"].iloc[-168:-144].to_numpy() if len(df) >= 168 else recent_24
    rolling_mean = float(np.mean(recent_24))

    rows = []
    for h_idx, fts in enumerate(future_ts):
        temp = float(next_day_temps_c[h_idx]) if next_day_temps_c and len(next_day_temps_c) == 24 else 26.0
        rows.append(
            {
                "ts": fts,
                "hour_of_day": fts.hour,
                "day_of_week": fts.day_of_week,
                "is_weekend": int(fts.day_of_week >= 5),
                "is_holiday": int(is_holiday),
                "temp_c": temp,
                "lag_24h": float(recent_24[h_idx]),
                "lag_168h": float(recent_168[h_idx]),
                "rolling_24h_mean": rolling_mean,
            }
        )
    fut_df = pd.DataFrame(rows)
    fut_df["seasonal_naive_kwh"] = np.clip(fut_df["lag_168h"].to_numpy(), 0.0, None)
    fut_df["random_forest_kwh"] = np.clip(rf.predict(fut_df[FEATURE_COLS]), 0.0, None)
    fut_df["lightgbm_kwh"] = np.clip(gbm.predict(fut_df[FEATURE_COLS]), 0.0, None)
    return fut_df[["ts", "hour_of_day", "seasonal_naive_kwh", "random_forest_kwh", "lightgbm_kwh"]]
