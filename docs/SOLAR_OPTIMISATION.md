# Solar & Tariff-Aware Optimisation

## Overview
Recommends optimal operating windows for flexible heavy loads (e.g., `Water Pump A`) using **Google OR-Tools** (`cp_model` CP-SAT) to minimise net grid electricity cost.

## Inputs & Constraints (`backend/ml/optimisation/scheduler.py`)
- **Base Demand**: Pulled from persisted LightGBM `demand_forecasts` when available, otherwise historical hourly mean from `aggregate_meter_readings`, with an explicit `default_fallback` flag only when no history exists.
- **Solar Generation**: `pvlib` clear-sky irradiance scaled by `peak_dc_kw` (or `solar_override_kw`).
- **Tariff**: Time-of-use ₹/kWh profile (default ₹8/kWh off-peak, ₹12/kWh 18:00–22:00, or `tariff_override_inr`).
- **Constraints**:
  - Exact required run duration (`required_hours`).
  - Permitted operating window (`allowed_start_hour` to `allowed_end_hour`).
  - Optional contiguous block constraint (`require_contiguous=True`).
  - Building maximum electrical capacity (`max_capacity_kw`).

## Control Boundary
Outputs **advisory recommendations only** (`schedule_recommendations`). No physical equipment control or relay actuation is implemented.
