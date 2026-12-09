# Demand Forecasting Pipeline

## Overview
Predicts hourly building electricity demand (kWh) over a 24-hour next-day horizon using historical consumption, calendar features, temperature (Open-Meteo), and solar context (`pvlib`).

## Models (`backend/ml/forecasting/models.py`)
1. **Seasonal Naive (`seasonal_naive`)**: 168-hour (7-day) lag baseline.
2. **Random Forest (`random_forest`)**: `RandomForestRegressor` (100 trees).
3. **LightGBM (`lightgbm`)**: Primary `LGBMRegressor` (150 estimators, `lr=0.05`).

## Features
`hour_of_day`, `day_of_week`, `is_weekend`, `is_holiday`, `temp_c`, `lag_24h`, `lag_168h`, `rolling_24h_mean`.

## Evaluation & Split Policy
- Uses strict **chronological train/test splitting** (`train_and_evaluate_forecasters`).
- Reports `mae_kwh`, `rmse_kwh`, and `wape_pct` on held-out later hours.
- `predict_next_day_24h` generates the next 24-hour forecast and persists LightGBM predictions to `demand_forecasts`.

## Reproducible CLI Script
```bash
cd backend
python -m scripts.train_eval_forecast --input path/to/hourly_kwh.csv --test-hours 168
```
