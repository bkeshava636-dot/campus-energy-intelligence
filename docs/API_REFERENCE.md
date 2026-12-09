# API Reference

Base URL: `/api/v1`

## Ingestion (Simulator / COMBED / Hardware)
- `POST /api/v1/ingest/aggregate` — Ingest aggregate main-meter readings (inference input only).
- `POST /api/v1/ingest/ground-truth` — Ingest isolated submeter/simulator ground truth (training & validation only).
- `POST /api/v1/ingest/context` — Ingest optional occupancy, PIR, water-flow, tank-level, and temperature context.

## Buildings & Overview
- `GET /api/v1/buildings` — List campus buildings and operating hours/capacities.
- `GET /api/v1/buildings/{code}/overview?source_type=simulated` — Latest aggregate power, solar, grid import, and load curve.

## NILM & Ground-Truth Validation
- `POST /api/v1/buildings/{code}/nilm/run?model_name=fhmm&source_type=simulated` — Run NILM inference from aggregate readings only.
- `GET /api/v1/buildings/{code}/nilm?model_name=fhmm&source_type=simulated` — Retrieve NILM predictions (`ac_w`, `lighting_w`, `lab_w`, `pump_w`, `residual_w`).
- `GET /api/v1/buildings/{code}/validation?model_name=fhmm&source_type=simulated` — Compare predictions against isolated ground truth and return MAE, NEE, Event F1, and Energy Explained.

## Waste Detection Alerts
- `POST /api/v1/buildings/{code}/alerts/scan?model_name=fhmm&source_type=simulated` — Scan NILM + context for waste/anomaly alerts.
- `GET /api/v1/alerts?building_code={code}` — List alerts with severity, confidence, time range, and evidence.
- `PATCH /api/v1/alerts/{alert_id}` — Staff confirmation/rejection (`{"status": "confirmed" | "rejected", "reviewed_by": "..."}`).

## Demand Forecasting & Solar Optimisation
- `GET /api/v1/buildings/{code}/forecast?source_type=simulated` — Held-out backtest metrics (`mae_kwh`, `rmse_kwh`, `wape_pct`) + 24h `next_day_series`.
- `POST /api/v1/optimisation/run` — Run OR-Tools scheduler for a flexible load and persist recommendation.
- `GET /api/v1/optimisation/schedules?building_code={code}` — List saved schedule recommendations.
