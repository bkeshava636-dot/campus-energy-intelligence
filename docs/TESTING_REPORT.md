# Testing Report — Campus Energy Intelligence

**Date:** 2026-12-09  
**Environment:** Windows, Python 3.14.7 (`.venv`), Node/Vite v6.4.6, TypeScript 5.6.3

---

## 1. Backend Test Suite (`pytest -v`)
Command:
```powershell
cd d:\Development\Projects\campus-energy-intelligence\backend
.\.venv\Scripts\python.exe -m pytest -v
```
**Result:** `10 passed, 5 warnings in 14.85s`

| Test | Scope | Status |
| :--- | :--- | :--- |
| `test_database_schema_consistency` | Verifies all 12 tables in `db/schema.sql` and SQLAlchemy metadata + new `waste_alerts` columns | PASSED |
| `test_nilm_preprocessing_and_combed_mapping` | Validation (NaNs, negative clamping), resampling, chronological split, COMBED channel mapping | PASSED |
| `test_all_five_anomaly_detectors` | After-hours AC, after-hours lighting, extended pump, night base-load, sudden spike + alert metadata | PASSED |
| `test_forecast_rmse_and_next_day` | `rmse_kwh` metric + 24-hour `predict_next_day_24h` output | PASSED |
| `test_ortools_contiguous_and_infeasible_window` | Contiguous block scheduling + infeasible window rejection (`ValueError`) | PASSED |
| `test_full_api_integration` | Aggregate, ground-truth, context ingestion -> NILM -> validation -> alerts scan/patch -> forecast -> OR-Tools | PASSED |
| `test_nilm_models_and_residual` | Threshold, FHMM, and PyTorch Seq2Point + non-negative residual | PASSED |
| `test_waste_detection_wording_guardrails` | Telemetry-backed wording rules for empty room & pump dry-running | PASSED |
| `test_forecasting_and_ortools_optimisation` | Chronological forecasting + solar-aware pump shifting | PASSED |
| `test_api_end_to_end` | Health, buildings, ingestion, NILM, validation, and optimisation endpoints | PASSED |

---

## 2. Frontend TypeScript & Production Build
Command:
```powershell
cd d:\Development\Projects\campus-energy-intelligence\frontend
.\node_modules\.bin\tsc.cmd --noEmit
npm.cmd run build
```
**Result:** Exit code `0` (`✓ 1989 modules transformed`, `✓ built in 6.60s`).

---

## 3. Not Yet Tested (Blocked on Simulator / External Data)
- End-to-end streaming against the friend's live Digital Campus Simulator.
- Real-world accuracy benchmark on a downloaded COMBED HDF5/CSV dataset (adapter and CLI script are implemented and unit-tested on synthetic data).
