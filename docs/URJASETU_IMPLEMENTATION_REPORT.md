# URJASETU – Implementation Report

**Product Name:** URJASETU  
**Tagline:** Intelligent Energy Management for Smart Campuses  
**Date:** 2026-12-10  

---

## 1. Features Implemented

1. **URJASETU Rebranding & Central Typography System**
   - Updated application title, SVG favicon, sidebar branding (`URJASETU / Smart Campus Energy`), header, and `README.md`.
   - Added CSS typography tokens (`--urja-text-page: 28px`, `--urja-text-section: 20px`, `--urja-text-card: 17px`, `--urja-text-body: 15px`, `--urja-text-table: 14px`, `--urja-text-secondary: 13px`, `--urja-text-metric: 30px`, `--urja-text-label: 12px`) in `frontend/src/index.css`.
2. **COMBED Dataset Transparency Panel (`CombedInfoPanel.tsx`)**
   - Automatically shown when `Source: COMBED` is selected and inside **Experiment Results**.
   - Displays exact chronological split (`58,133` training samples / `484.4 hours` / `20.2 days`; `24,915` held-out test samples / `207.6 hours` / `8.65 days`; `83,048` total samples at `30s` intervals), `47.06%` submeter coverage, `Missing: Water Pump` (never fabricated), and offline benchmark comparison (`Threshold: 1315.12 W`, `FHMM: 1113.55 W`, `Seq2Point: 683.24 W` highlighted as best reported model).
3. **Classroom Timetable & Energy Monitoring (`09:00–17:00 IST`)**
   - Independent database-backed timetables for `Classroom 1 – Class A`, `Classroom 2 – Class B`, `Classroom 3 – Class C`, and `Classroom 4 – Class D`.
   - Editable activity types (`regular_class`, `laboratory`, `library`, `break`, `lunch`, `free_period`, `special_event`), Approved Event overrides, and configurable persistence grace thresholds (`ac: 5m`, `lighting: 5m`, `projector: 2m`, `lab_equipment: 5m`, `fans: 5m`).
   - Reusable `Asia/Kolkata` timetable-aware rule engine (`backend/ml/anomaly/timetable_engine.py`) with duplicate prevention, persistence filtering, cross-room laboratory checks, and Confirm / Reject / Resolve / View Details actions.
4. **URJASETU 9-Step Live Campus Demonstration (`RUN LIVE DEMO`)**
   - Prominent `RUN LIVE DEMO` button in the top navigation bar.
   - Deterministic (`seed=42`) 9-step backend-backed walkthrough (`Start`, `Pause`, `Resume`, `Next Step`, `Restart`, `Exit`) covering Normal Operation, COMBED Benchmark, Timetable Monitoring, Classroom Library Waste, Laboratory Equipment Waste, NILM Validation, Demand Forecasting, OR-Tools Solar Optimisation, and Final Campus Summary.
   - Demo alerts are isolated via `is_demo = True` and cleaned up on `Exit Demo` or `Restart Demo`.

---

## 2. Files Modified & Created

### Backend
- `backend/app/models.py` (modified): Added `Classroom`, `TimetableEntry`, `ApprovedClassroomEvent`, `TimetableRuleConfig`, and `TimetableWasteAlert`.
- `backend/app/seed.py` (modified): Added idempotent `seed_timetables(db)` for the 4 classrooms and default persistence grace rules.
- `backend/ml/anomaly/timetable_engine.py` (created): Reusable `Asia/Kolkata` timetable-aware rule engine (`evaluate_timetable_snapshot`).
- `backend/app/routers/timetable.py` (created): REST endpoints for classrooms, timetables, persistence rules, approved events, waste checks, and alert review.
- `backend/app/routers/demo.py` (created): Deterministic 9-step Live Demo controller.
- `backend/app/main.py` (modified): Registered `timetable.router` and `demo.router`; updated FastAPI title/description to URJASETU.
- `backend/tests/test_urjasetu_features.py` (created): Regression tests for COMBED metadata integrity, timetable rules/persistence/deduplication, and Live Demo lifecycle.

### Frontend & Documentation
- `frontend/index.html` (modified): Updated `<title>` and inline SVG favicon.
- `frontend/src/index.css` (modified): Added central URJASETU typography tokens and utility classes.
- `frontend/src/services/api.ts` (modified): Added typed timetable and demo API client methods.
- `frontend/src/components/CombedInfoPanel.tsx` (created): COMBED dataset & benchmark transparency panel.
- `frontend/src/components/ClassroomTimetablePanel.tsx` (created): 4-classroom timetable editor, rule thresholds, and alert management UI.
- `frontend/src/components/LiveDemoPanel.tsx` (created): Interactive 9-step Live Demo controller UI.
- `frontend/src/App.tsx` (modified): Rebranded sidebar/header to URJASETU, added `RUN LIVE DEMO` button, wired 10 navigation tabs, and applied typography tokens.
- `README.md` (modified): Updated product branding and capability overview.
- `docs/URJASETU_IMPLEMENTATION_REPORT.md` (created): This report.

---

## 3. Database Changes

Added five SQLAlchemy tables (auto-created via `Base.metadata.create_all(bind=engine)` without modifying or deleting existing tables/data):
- `classrooms`
- `timetable_entries` (`UniqueConstraint("classroom_id", "start_time", "end_time")`)
- `approved_classroom_events`
- `timetable_rule_configs`
- `timetable_waste_alerts` (`is_demo` boolean flag isolates demo alerts from normal records)

---

## 4. New API Endpoints

- `GET /api/v1/classrooms`
- `GET /api/v1/timetables`
- `POST /api/v1/timetables`
- `PUT /api/v1/timetables/{entry_id}`
- `DELETE /api/v1/timetables/{entry_id}`
- `GET /api/v1/timetables/rules`, `PUT /api/v1/timetables/rules/{category}`
- `GET /api/v1/timetables/approved-events`, `POST /api/v1/timetables/approved-events`, `DELETE /api/v1/timetables/approved-events/{event_id}`
- `POST /api/v1/timetables/check`
- `GET /api/v1/timetables/alerts`, `PATCH /api/v1/timetables/alerts/{alert_id}`
- `GET /api/v1/demo/status`
- `POST /api/v1/demo/start`, `/step`, `/pause`, `/resume`, `/restart`, `/exit`

---

## 5. COMBED Dataset Information Displayed

- **Dataset**: IIITD COMBED (Academic Block)
- **Sampling Interval**: `30 seconds`
- **Training Data**: `58,133` samples (`484.4 hours` / `20.2 days`, `2014-06-02 07:56 UTC` → `2014-06-22 12:22 UTC`)
- **Testing Data (Held-Out)**: `24,915` samples (`207.6 hours` / `8.65 days`, `2014-06-22 12:22:30 UTC` → `2014-07-01 03:59:30 UTC`)
- **Total Dataset**: `83,048` samples (`692.1 hours` / `28.84 days`)
- **Mapped Categories**: `AC`, `Lighting`, `Lab Equipment` (`47.06%` submeter coverage)
- **Missing Category**: `Water Pump` (explicitly marked unavailable)
- **Offline Benchmark MAEs**: `Threshold: 1315.12 W`, `FHMM: 1113.55 W`, `Seq2Point: 683.24 W` (Best)

---

## 6. Four Classroom Timetables (09:00–17:00 IST)

- **Classroom 1 – Class A**: P1 Regular, P2 Regular, Short Break, P3 Laboratory, P4 Regular, Lunch, P5 Library, P6 Regular, Short Break, P7 Regular.
- **Classroom 2 – Class B**: P1 Library, P2 Regular, Short Break, P3 Regular, P4 Laboratory, Lunch, P5 Regular, P6 Library, Short Break, P7 Regular.
- **Classroom 3 – Class C**: P1 Regular, P2 Laboratory, Short Break, P3 Library, P4 Regular, Lunch, P5 Regular, P6 Regular, Short Break, P7 Library.
- **Classroom 4 – Class D**: P1 Regular, P2 Library, Short Break, P3 Regular, P4 Regular, Lunch, P5 Laboratory, P6 Regular, Short Break, P7 Regular.

---

## 7. Timetable Alert Logic

1. Evaluates current time in `Asia/Kolkata` against each classroom's scheduled slot (`09:00–17:00`).
2. Treats `library`, `laboratory`, `break`, `lunch`, and `free_period` as **scheduled unoccupied** (never claims "confirmed physically empty" without occupancy sensors).
3. Suppresses alerts when `approved_event` is set on the slot, `activity_type == "special_event"`, or an `ApprovedClassroomEvent` covers the date/time.
4. Enforces configurable persistence grace periods (`ac: 5m`, `lighting: 5m`, `projector: 2m`, `lab_equipment: 5m`, `fans: 5m`) before creating an alert.
5. Checks cross-room laboratory occupancy: `lab_equipment` is permitted when any classroom has `laboratory` scheduled; otherwise triggers a lab waste alert after the grace period.
6. Prevents duplicate `pending_confirmation` alerts by updating `last_seen_at`, `duration_minutes`, and `estimated_extra_kwh`.

---

## 8. Demo Workflow

1. Step 1: Normal Campus Operation (resets simulator seed `42`, advances steps, syncs DB, runs aggregate-only FHMM NILM).
2. Step 2: COMBED Dataset Demonstration (loads `nilm_combed_academic_block.json`).
3. Step 3: Classroom Timetable Monitoring (evaluates all 4 classrooms at `14:15 IST`).
4. Step 4: Classroom Energy Waste Scenario (Classroom 1 AC + Lights ON during Library period `14:00–15:00` past 5m threshold).
5. Step 5: Laboratory Energy Scenario (verifies 0 alerts during Class A's `11:30` lab session, then triggers alert during `13:30` Lunch).
6. Step 6: NILM Accuracy Demonstration (evaluates against isolated ground truth without leakage).
7. Step 7: Demand Forecasting (next 24h forecast).
8. Step 8: Solar Optimisation (OR-Tools advisory schedule for `Water Pump A`).
9. Step 9: Final Campus Summary (campus total kW, NILM estimates, timetable alerts, advisory savings & estimated CO₂ impact at `0.82 kg CO2/kWh`).

---

## 9. Test Results

- **Backend `pytest -q`**: `33 passed, 7 warnings in 23.20s` (including all 3 new tests in `tests/test_urjasetu_features.py`).
- **Frontend TypeScript & Build**: `tsc --noEmit` + `vite build` exited with code `0` (`dist/assets/index-BEqs2t2u.js` 71.76 kB, `dist/assets/DigitalCampusTwin3D-CpY1xhNf.js` 52.42 kB).
- **Live Browser Verification (`http://localhost:5173`)**:
  - Verified URJASETU branding, 10 tabs, `Source: COMBED` info panel (`58,133` / `24,915` samples, `47.06%`, `Missing: Water Pump`, `Seq2Point 683.24 W`), `Classroom Timetable` (all 4 classrooms & `POST /api/v1/timetables/check` 200 OK), and `RUN LIVE DEMO` (`Start`, `Pause`, `Resume`, auto-advance, `Exit Demo`).
  - `0` console errors and `0` HTTP `4xx`/`5xx` errors.

---

## 10. Known Limitations

- Physical occupancy/PIR sensors are not connected; timetable rules distinguish "scheduled unoccupied" from "confirmed physically empty".
- COMBED Academic Block covers `47.06%` of aggregate power and lacks a `water_pump` submeter channel.
- All OR-Tools schedules and tariff/CO₂ figures are advisory estimates, not physical equipment actuation.

---

## 11. Browser Evidence

- Host-verified live browser screenshot: `C:/Users/bhrao/.gemini/antigravity/brain/2caaa3e9-2438-4585-b89d-18c2696964ef/browser_evidence/0ab5273a-a01c-4f59-a0a6-29efd356a597/final_step_18.png`.

---

## 12. Instructions for Running the Application

```powershell
# Backend
cd d:\Development\Projects\campus-energy-intelligence\backend
.\.venv\Scripts\python.exe -m uvicorn app.main:app --port 8000

# Frontend
cd d:\Development\Projects\campus-energy-intelligence\frontend
npm.cmd run dev -- --host 0.0.0.0
```

Open `http://localhost:5173`.

---

## 13. Instructions for Running the Live Demo

1. Click **RUN LIVE DEMO** in the top navigation bar (or **Live Demo** in the left sidebar).
2. Watch the 9 deterministic steps auto-advance, or use **Pause Demo**, **Resume Demo**, **Next Step**, **Restart Demo**, and **Exit Demo**.
3. Exiting automatically cleans up isolated `is_demo=true` records without affecting saved timetables or normal alerts.
