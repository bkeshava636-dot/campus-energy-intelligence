# Bug Fix Changelog

| File Modified | Bug Identified | Fix Applied | Regression Test Added | Verification Result |
| :--- | :--- | :--- | :--- | :--- |
| `backend/app/routers/analytics.py` | Repeated `POST /alerts/scan` created duplicate `WasteAlert` rows | Deduplicate on `(building_id, alert_type, detected_at)` and update existing alert fields | `test_alert_scan_deduplicates_repeated_scans` | PASSED (`22 passed`) |
| `backend/app/schemas.py`, `backend/app/routers/analytics.py` | Invalid optimisation windows/overrides caused unhandled HTTP 500 | Added `@model_validator` (`422`) and `try/except (ValueError, RuntimeError)` (`400`) | `test_optimisation_invalid_window_returns_422_not_500` | PASSED (`22 passed`) |
| `backend/app/twin_bridge.py`, `backend/app/routers/twin.py` | Unsynchronized concurrent simulator mutations & stale `TelemetryContext` rows | Added `threading.Lock` on `twin_runtime` and upsert for `TelemetryContext` in `sync_twin_to_db` | `test_twin_control_step_and_sync_works` | PASSED (`22 passed`) |
| `backend/app/twin_bridge.py` | Repeated `FhmmNilmModel` allocation on 4s polling & false `water_pump` on pump-free buildings | Cached per-building `FhmmNilmModel` and masked `water_pump` to `[0.0]` when absent | `test_twin_bridge_masks_absent_water_pump_for_academic_block` | PASSED (`22 passed`) |
| `frontend/src/components/DigitalCampusTwin3D.tsx` | Unhandled promise rejection in `handleToggleApp` | Added `try/catch` setting component `error` state | `tsc.cmd --noEmit && npm.cmd run build` | PASSED (`exit 0`) |
