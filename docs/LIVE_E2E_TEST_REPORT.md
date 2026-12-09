# Live E2E Verification Report — Campus Energy Intelligence

**Date:** 2026-12-10  
**Environment:** Windows, FastAPI + Uvicorn (`http://127.0.0.1:8000`), React + Vite (`http://localhost:5173`), Digital Campus Simulator + 3D Twin (`digital_campus_simulator` + `twin_bridge.py`).

---

## 1. Environment & Startup Instructions
1. **Backend:**
   ```powershell
   cd d:\Development\Projects\campus-energy-intelligence\backend
   .\.venv\Scripts\python.exe -m uvicorn app.main:app --port 8000
   ```
2. **Frontend:**
   ```powershell
   cd d:\Development\Projects\campus-energy-intelligence\frontend
   npm.cmd run dev
   ```
3. **E2E Verification Script:**
   ```powershell
   cd d:\Development\Projects\campus-energy-intelligence\backend
   .\.venv\Scripts\python.exe -m scripts.live_e2e_verify
   ```

---

## 2. Scenario Results (Observed API & Browser Evidence)
Evidence JSON: `backend/experiments/results/live_e2e_evidence.json`  
3D Twin Browser Screenshot: `C:/Users/bhrao/.gemini/antigravity/brain/2caaa3e9-2438-4585-b89d-18c2696964ef/browser_evidence/5b48efa0-f9d9-4eea-8686-433fa360a01d/final_step_26.png`

| Scenario | Actions Performed | Expected Result | Actual Result | Status |
| :--- | :--- | :--- | :--- | :---: |
| **A: Normal Campus Operation** | Cleared scenarios, stepped simulator (`steps=4`), synced to DB, ran `FHMM` NILM & validation on `academic_block` | 4 buildings active; aggregate power reaches backend; NILM estimates + residual & validation metrics computed | `total_campus_power_kw: 33.341`, 4 buildings synced (`40` agg, `55` gt), `nilm/run` `phase2-v2.0` (`65` samples), `validation_mae_w: 516.91 W`, `residual_fraction: 0.2093` | **PASS** |
| **B: After-Hours AC Operation** | Injected `ac_after_hours` on `academic_block` (`ab_ac_1`, `120 min`, `1.4x`), synced, ran NILM & alert scan | Aggregate & NILM estimates respond; waste alert flagged; 3D Twin reflects alert | `academic_block` agg `13.9373 kW`, `twin_nilm_estimates_kw.ac_system: 3.0 kW`, `unknown_residual: 7.137 kW`, 1 Twin alert + 3 backend alerts scanned | **PASS** |
| **C: Extended Pump Operation** | Injected `pump_abnormal` on `hostel` (`hs_pump_1`, `180 min`, `include_pump_telemetry: true`), synced & scanned | Hostel alert flagged using telemetry without claiming dry-running via aggregate-only NILM | `hostel` Twin alert `Pump Abnormal` (`warning`) at `hostel_f0 / hostel_common`, backend scanned 1 alert | **PASS** |
| **D: Solar & Flexible-Load Scheduling** | Clicked `Optimise Water Pump A` in UI & called `POST /api/v1/optimisation/run` (`required_hours=2`) | Advisory schedule generated shifting pump to solar hours with cost savings; no equipment actuation | Recommended `12:00 – 14:00` (`chosen_hours: [12, 13]`), avg solar `7.87–7.88 kW`, savings `₹24` (`615.66` → `591.66`), `advisory_only: true` | **PASS** |
| **3D Digital Twin (Browser)** | Opened `http://localhost:5173` → `3D Digital Twin`, tested building/floor/room navigation & `Ground Truth` vs `NILM Estimates` toggle | WebGL canvas renders all 4 buildings (`Academic Block`, `Computer Laboratory`, `Library`, `Hostel`), navigation & mode toggle work | HTTP 200 on `/api/v1/twin/hierarchy`, 0 console/network errors, all 4 buildings & room breadcrumbs verified | **PASS** |

---

## 3. Bugs Found & Fixes Applied
1. **Fixed-Percentage Priors in `twin_bridge.py` (Fixed)**:
   - *Issue:* `estimate_categories_from_aggregate()` previously divided `aggregate_power_kw` by hardcoded percentage priors, violating the rule against fixed percentage splitting.
   - *Fix:* Updated `estimate_categories_from_aggregate()` in `backend/app/twin_bridge.py` to call `infer_from_aggregate_records(..., model_name="fhmm")` using aggregate history only.
2. **Simulator-to-DB Sync Gap (Fixed)**:
   - *Issue:* Simulator ticks in `twin_runtime` remained in memory and were not persisted to `aggregate_meter_readings`, `ground_truth_submeter_readings`, or `telemetry_context` for the main dashboard tabs.
   - *Fix:* Added `POST /api/v1/twin/sync` in `backend/app/routers/twin.py` and auto-invoked `sync_twin_to_db()` inside `control_sim` (`step`) and `inject_twin_scenario`.

---

## 4. Known Limitations
- **Test Fixture vs. Simulator Date Ordering**: If `pytest` is run against the default `campus_energy.db` before launching the UI, `pytest` fixtures insert `2026-12-09`/`2026-12-10` timestamps which sort ahead of the simulator's default `2026-01-05` start date in `ORDER BY ts DESC`. Delete `backend/campus_energy.db` before a clean live demo.
- **Unfitted FHMM Default States on Simulator**: `twin_bridge.py` runs `FhmmNilmModel` with default nominal states without reading ground truth; accuracy varies by building until an offline simulator training pass is run.

---

## 5. Final Verification & Demo Readiness Assessment
- **Backend (`pytest -v`)**: `18 passed, 5 warnings in 28.66s` (after all fixes).
- **Frontend (`tsc.cmd --noEmit` & `npm.cmd run build`)**: Exited with code `0`.
- **Assessment:** **Demo-Ready** (start with a clean `backend/campus_energy.db` so `Overview` displays live `2026-01-05` simulator readings immediately).
