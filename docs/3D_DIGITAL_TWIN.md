# 3D Digital Campus Twin – Technical Documentation

## 1. Architecture
The **3D Digital Campus Twin** integrates the **Digital Campus Simulator** (`digital_campus_simulator/`) with the **Campus Energy Intelligence** FastAPI backend (`backend/app/routers/twin.py`) and React + Three.js frontend (`frontend/src/components/DigitalCampusTwin3D.tsx`).

## 2. Campus Hierarchy
- `academic_block` (Academic Block): Ground Floor (Reception, Classroom 1, Classroom 2, Faculty Room, Corridor) & First Floor (Classroom 3, Classroom 4, Seminar Hall, Faculty Room & Corridor)
- `computer_lab` (Computer Laboratory): Computer Lab 1, Computer Lab 2, Networking Lab, Server Room
- `library` (Library): Reading Hall, Computer Section, Book Storage, Staff Room
- `hostel` (Hostel): Ground Floor (Common Hall, Kitchen, Utility Area with `hostel_pump_1`, Corridors) & First Floor (Dormitory Wing A, Dormitory Wing B, Corridors)

## 3. Backend APIs (`/api/v1/twin`)
- `GET /api/v1/twin/hierarchy`
- `POST /api/v1/twin/appliances/{appliance_id}/state`
- `POST /api/v1/twin/control`
- `POST /api/v1/twin/scenarios`
- `DELETE /api/v1/twin/scenarios`

## 4. Ground-Truth vs NILM Separation
`estimate_categories_from_aggregate()` in `backend/app/twin_bridge.py` receives only `building_id`, `aggregate_power_kw`, and `timestamp`. Ground truth is kept separate and toggled independently in the 3D inspector.

## 5. How to Run
- **Backend:** `uvicorn app.main:app --reload` (from `backend/`)
- **Frontend:** `npm install && npm run dev` (from `frontend/`)
- **Standalone Simulator:** `streamlit run app.py` (from `digital_campus_simulator/`)
