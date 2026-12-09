# Technical Audit — Campus Energy Intelligence

**Audit Date:** 2026-12-09  
**Scope:** Full pre-simulator repository audit (backend, ML pipelines, database schema, API contracts, frontend dashboard, tests).

---

## 1. What Was Already Working
- **Repository & Git**: Clean monorepo structure (`backend/`, `frontend/`, `db/`, `docs/`) on `main` (`e4b6ea4`) with `.gitignore` excluding `.venv`, `node_modules`, `dist`, and `*.db`.
- **Simulator Contract**: `docs/SIMULATOR_CONTRACT.md` defines `/api/v1/ingest/aggregate`, `/api/v1/ingest/ground-truth`, and `/api/v1/ingest/context` with strict ground-truth isolation.
- **Database Core**: `db/schema.sql` and `backend/app/models.py` define all 11 core tables (`buildings`, `appliances`, `aggregate_meter_readings`, `ground_truth_submeter_readings`, `telemetry_context`, `timetables_and_holidays`, `nilm_predictions`, `waste_alerts`, `solar_tariff_profiles`, `demand_forecasts`, `schedule_recommendations`, `evaluation_runs`).
- **NILM Models**: `ThresholdNilmModel`, `FhmmNilmModel`, and `Seq2PointNilmModel` (PyTorch) exist and preserve `residual_w`.
- **Forecasting & Optimisation**: `SeasonalNaive`, `RandomForest`, `LightGBM`, `pvlib` clear-sky + Open-Meteo client, and Google OR-Tools CP-SAT scheduler exist and pass basic unit tests.
- **Frontend Build**: Vite + React + Tailwind v4 + Recharts builds cleanly (`tsc && vite build`).

---

## 2. Identified Gaps & Incomplete Implementations

| Area | Gap / Issue Found | Planned Fix |
| :--- | :--- | :--- |
| **NILM Pipeline** | Lacks dedicated data validation (NaNs, negative values, duplicates), uniform timestamp alignment/resampling, chronological train/test splitting helper, and reproducible CLI training/evaluation script. | Add `backend/ml/nilm/preprocessing.py` and `backend/scripts/train_eval_nilm.py`; expand `combed_adapter.py` with validation. |
| **Forecasting** | Missing `rmse_kwh` metric; `/buildings/{code}/forecast` returns held-out backtest only without next-day 24h forecast output or `DemandForecast` persistence; no standalone CLI training script. | Add `rmse_kwh` to `evaluate_forecast()`, add `predict_next_day()` in `ml/forecasting/models.py`, persist forecasts, and add `backend/scripts/train_eval_forecast.py`. |
| **Anomaly Detection** | Missing **unexpected night base-load** and **sudden consumption increase** detectors. `WasteAlert` schema/DB lacks `severity`, `time_range_start`, `time_range_end`, and `confidence`. | Add both detectors to `ml/anomaly/detector.py`; add `severity`, `time_range_start`, `time_range_end`, `confidence` to `schema.sql`, `models.py`, `schemas.py`. |
| **Solar Optimisation** | `/optimisation/run` uses a hardcoded `base_demand_kw` array instead of reading forecasted/historical demand when available; lacks configurable tariff/solar/load parameters in API request. | Wire `base_demand_kw` to LightGBM forecast / historical hourly average (with explicit `is_default_base_load` flag when absent) and expose tariff/load config options. |
| **Frontend Dashboard** | All API calls inline in `App.tsx` without a reusable service layer, loading states, or error banners; missing RMSE display and new alert fields (`severity`, `confidence`, `time range`). | Extract `frontend/src/services/api.ts`, add loading/error/provenance states across all 6 tabs, and surface all new metrics/alert fields. |
| **Testing** | Only 4 tests in `test_pipeline.py`; missing dedicated tests for context ingestion, alert confirmation/rejection, unexpected night base-load, sudden spikes, RMSE, and schema consistency. | Expand `backend/tests/` with comprehensive API integration, DB schema, and ML pipeline tests. |
