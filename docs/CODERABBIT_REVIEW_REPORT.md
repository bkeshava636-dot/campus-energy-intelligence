# Comprehensive Code Review Report — Campus Energy Intelligence

**Date:** 2026-12-10  
**HEAD Reviewed:** `f1da4d1` (`main`)  
**Review Method:** Comprehensive manual architectural, ML, backend, frontend, 3D Digital Twin, security, and performance review (`coderabbit` CLI not installed on host).

---

## 1. Executive Summary
The Campus Energy Intelligence platform has a clean, modular architecture separating aggregate ingestion, isolated ground-truth validation, ML pipelines (NILM, Anomaly Detection, LightGBM Forecasting, OR-Tools Optimisation), the Digital Campus Simulator, and the React + Three.js 3D Digital Twin. Five genuine bugs (3 HIGH, 1 MEDIUM, 1 LOW) were identified, reproduced, fixed, and covered with regression tests.

---

## 2. Architecture Reviewed
- **Backend:** FastAPI (`app/main.py`, `routers/ingest.py`, `routers/analytics.py`, `routers/twin.py`), SQLAlchemy (`app/models.py`, `db/schema.sql`), `app/twin_bridge.py`.
- **ML & Optimisation:** `ml/nilm/` (`models.py`, `preprocessing.py`, `combed_adapter.py`, `inference_service.py`), `ml/evaluation/` (`metrics.py`, `validation_service.py`), `ml/anomaly/detector.py`, `ml/forecasting/` (`models.py`, `solar_weather.py`), `ml/optimisation/scheduler.py`.
- **Frontend & 3D Twin:** `frontend/src/App.tsx`, `frontend/src/services/api.ts`, `frontend/src/types/digitalTwin.ts`, `frontend/src/components/DigitalCampusTwin3D.tsx`.

---

## 3. Issues Identified & Severity Breakdown

### Critical Issues (0)
None found. Zero hardcoded secrets, zero SQL injection vectors, zero ground-truth leakage into `inference_service.py`, and zero physical equipment control endpoints.

### High-Severity Issues (3)
1. **Duplicate Waste Alerts on Repeated Scans (`backend/app/routers/analytics.py`)**:
   - *Root Cause:* `scan_waste_alerts()` unconditionally inserted new `WasteAlert` rows on every scan, creating duplicate alerts for the same `(building_id, alert_type, detected_at)`.
   - *Fix:* Added deduplication lookup and in-place update of `time_range_end`, `estimated_power_kw`, `estimated_extra_kwh`, and `evidence`.
2. **Unhandled HTTP 500 on Invalid Optimisation Constraints (`backend/app/schemas.py`, `backend/app/routers/analytics.py`)**:
   - *Root Cause:* Invalid operating windows (`allowed_end_hour <= allowed_start_hour` or `required_hours > window`) or mismatched override arrays raised uncaught `ValueError`/`RuntimeError` in `optimise_flexible_schedule()`.
   - *Fix:* Added Pydantic `@model_validator` checks (returning HTTP `422`) and `try/except (ValueError, RuntimeError)` (returning HTTP `400`).
3. **Simulator Thread Safety & Missing `TelemetryContext` Updates (`backend/app/twin_bridge.py`, `backend/app/routers/twin.py`)**:
   - *Root Cause:* Concurrent FastAPI requests could mutate `twin_runtime.sim` without locking, and `sync_twin_to_db()` skipped updating existing `TelemetryContext` rows.
   - *Fix:* Added `threading.Lock` (`twin_runtime.lock`) around all simulator mutations and updated existing `TelemetryContext` rows during sync.

### Medium-Severity Issues (1)
4. **Uncached `FhmmNilmModel` & False `water_pump` Estimates on Pump-Free Buildings (`backend/app/twin_bridge.py`)**:
   - *Root Cause:* `estimate_categories_from_aggregate()` instantiated a fresh `FhmmNilmModel()` on every 4-second poll and kept `water_pump: [0, 1000]` active for buildings without pumps (e.g., `academic_block`).
   - *Fix:* Cached per-building `FhmmNilmModel` instances in `TwinRuntime.get_nilm_model()` and set `water_pump` states to `[0.0]` for buildings without a pump in `twin_runtime.config`.

### Low-Severity Issues (1)
5. **Unhandled Promise Rejection in 3D Twin Toggle (`frontend/src/components/DigitalCampusTwin3D.tsx`)**:
   - *Root Cause:* `handleToggleApp()` awaited `api.toggleTwinAppliance()` without `try/catch`.
   - *Fix:* Wrapped in `try/catch` and surfaced errors via `setError()`.

---

## 4. Tests Executed & Results
- **Backend (`pytest -v`)**: `22 passed, 5 warnings in 21.17s` (including 4 new regression tests in `backend/tests/test_code_review_regressions.py`).
- **Frontend (`tsc.cmd --noEmit` & `npm.cmd run build`)**: Exited with code `0` (`✓ 1992 modules transformed`, `✓ built in 7.34s`).

---

## 5. Remaining Known Limitations
- **Frontend Bundle Size:** `dist/assets/index-*.js` is `1,088.37 kB` (`291.64 kB` gzip) due to Three.js + Recharts in a single chunk (acceptable for hackathon demo; lazy-loading `DigitalCampusTwin3D` can split it later).
- **Test DB Date Ordering:** Running `pytest` against the default `campus_energy.db` leaves `2026-12-09`/`2026-12-10` rows that sort ahead of the simulator's `2026-01-05` start date; delete `backend/campus_energy.db` before a clean live demo.
- **Unfitted Simulator FHMM:** Real-time Twin inference uses default nominal states rather than simulator-fitted states until offline training is run on simulator exports.

---

## 6. Final Readiness Assessment
**HACKATHON DEMO READY** (with the operational note to start from a clean `backend/campus_energy.db` before demoing).
