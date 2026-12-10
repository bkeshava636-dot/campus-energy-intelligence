# URJASETU – Campus Energy Intelligence

**Intelligent Energy Management for Smart Campuses**

AI-Powered Energy Monitoring & Optimisation Platform combining **Non-Intrusive Load Monitoring (NILM)**, **Classroom Timetable-Aware Waste Detection**, **Energy Waste & Anomaly Detection**, **Next-Day Demand Forecasting**, **Solar & Tariff-Aware Optimisation (OR-Tools)**, a **3D Digital Campus Twin**, and an **Interactive 9-Step Live Campus Demonstration**.

> **Note on Simulator**: The Digital Campus Simulator is developed separately and integrates via the [Simulator Data Contract](docs/SIMULATOR_CONTRACT.md) (REST ingestion endpoints or CSV import).

## Architecture & Critical Principles

1. **Zero Ground-Truth Leakage**: Inference pipelines receive **only** aggregate building meter readings (`aggregate_meter_readings`). Independent submeter or simulator ground-truth labels (`ground_truth_submeter_readings`) are stored separately for offline training and accuracy evaluation.
2. **Evidence-Backed Alerts**:
   - Empty-room lighting/AC claims require occupancy/PIR telemetry; otherwise alerts are phrased as *"Possible after-hours AC/lighting operation"*.
   - Confirmed pump dry-running claims require flow/water-level telemetry; otherwise alerts are phrased as *"Abnormal pump-operation alert"*.
3. **Recommendation-Only Control**: The OR-Tools optimiser recommends operating windows for flexible loads; it does not directly actuate physical equipment.
4. **Honest Evaluation & Provenance**: Every dataset (`simulated`, `combed`, `real_hybrid`) is tagged and evaluated separately on chronological held-out splits.

## Repository Structure

```text
campus-energy-intelligence/
├── backend/
│   ├── app/                # FastAPI application, SQLAlchemy models, API routers
│   ├── ml/
│   │   ├── nilm/           # Threshold, FHMM, PyTorch Seq2Point, COMBED adapter
│   │   ├── evaluation/     # MAE, NEE, Event F1, Energy Explained, Residual %
│   │   ├── anomaly/        # Isolation Forest + timetable/telemetry evidence fusion
│   │   ├── forecasting/    # Seasonal Naive, Random Forest, LightGBM + pvlib + Open-Meteo
│   │   └── optimisation/   # Google OR-Tools solar & tariff-aware scheduler
│   ├── tests/              # End-to-end pipeline & contract tests
│   └── requirements.txt
├── db/
│   └── schema.sql          # Full PostgreSQL / Supabase DDL
├── docs/
│   └── SIMULATOR_CONTRACT.md
└── frontend/               # React + Vite + Tailwind CSS + Recharts dashboard
```

## Quickstart

### Backend (FastAPI + ML)
```bash
cd backend
python -m venv .venv
# Windows: .venv\Scripts\activate  |  Linux/Mac: source .venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --reload --port 8000
```

### Frontend (React + Vite)
```bash
cd frontend
npm install
npm run dev
```

## Key URJASETU Capabilities
- **COMBED Dataset Benchmark Transparency**: Displays exact IIITD COMBED Academic Block chronological split (`58,133` training / `24,915` held-out testing samples at `30s` intervals, `47.06%` submeter coverage, `Water Pump` unavailable) and offline benchmark metrics (`Threshold: 1315.12 W`, `FHMM: 1113.55 W`, `Seq2Point: 683.24 W`).
- **Classroom Timetable & Energy Monitoring**: Independent, database-persisted `09:00–17:00 IST` timetables for `Classroom 1 (Class A)` through `Classroom 4 (Class D)` with configurable persistence grace thresholds (`AC: 5m`, `Lighting: 5m`, `Projector: 2m`, `Lab Equipment: 5m`, `Fans: 5m`), approved-event overrides, and cross-room laboratory monitoring.
- **URJASETU Live Campus Demonstration**: Deterministic 9-step walkthrough (`RUN LIVE DEMO`) wired to live backend simulator, NILM, timetable, forecasting, and OR-Tools endpoints with isolated `is_demo` records.
