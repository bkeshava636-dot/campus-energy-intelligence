# Final Stability Report — Campus Energy Intelligence

**Date:** 2026-12-10  
**Commit:** Final Improvement Phase (after `a1a7cc4`)

---

## 1. Database & Test Isolation
- **Pytest DB Isolation (`backend/tests/conftest.py`):** All automated tests now run against an isolated temporary SQLite database (`test_campus_energy.db` in system temp), guaranteeing `backend/campus_energy.db` is never modified or polluted by `pytest` fixture timestamps (`test_pytest_does_not_touch_live_demo_db` PASSED).
- **Backup & Recovery (`test_sqlite_backup_and_recovery`):** Verified SQLite online `.backup()` and table integrity recovery (`4` buildings restored cleanly).
- **Duplicate Ingestion & Simulator Reset:** Verified idempotent aggregate ingestion (`inserted: 0` on duplicate timestamp) and clean simulator scenario reset (`0` active alerts after `reset`).

---

## 2. Backend & ML Verification
- **Pytest Suite:** `26 passed, 5 warnings in 18.52s` (all 5 warnings originate inside third-party `starlette.testclient` and `pvlib` internals; zero warnings from project code).
- **Ground-Truth Isolation:** Confirmed `ml/nilm/inference_service.py` has zero imports or queries against `GroundTruthSubmeterReading`.
- **Forecasting Leakage:** Confirmed `lag_24h`, `lag_168h`, and `rolling_24h_mean` (`shift(1)`) are strictly backward-looking.

---

## 3. Security Review
- `.env` is excluded via `.gitignore`; `.env.example` contains only non-secret defaults.
- CORS is restricted to `http://localhost:5173,http://127.0.0.1:5173`.
- All DB queries use SQLAlchemy ORM parameterized bindings (no raw string SQL interpolation).
- All ingestion and optimisation payloads are validated via Pydantic v2 (`ge=0.0`, `Literal[...]`, `@model_validator`).
- No authentication/authorization layer is implemented (intended for local/campus intranet hackathon demo).
