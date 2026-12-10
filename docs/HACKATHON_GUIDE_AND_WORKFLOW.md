# Campus Energy Intelligence — Complete Workflow, User Guide & Hackathon Jury Playbook

This guide explains the **end-to-end architecture**, **how every component works**, **how to operate every button on the website**, and **how to present the 5–7 minute live demo to the hackathon jury**.

---

## 1. How the Project Works (End-to-End Workflow)

```text
[1. Data Sources]
   Digital Campus Simulator (4 Buildings, 1-30s)  OR  COMBED Dataset / Smart Meter
         │
         ├──► Aggregate Main Meter Only (total_power_w)
         │          └──► POST /api/v1/ingest/aggregate
         │                    │
         │                    ▼
         │         [2. NILM Inference Engine] (Never sees Ground Truth)
         │             • Threshold / FHMM / Seq2Point (PyTorch)
         │             • Outputs: AC, Lighting, Lab, Water Pump + Unknown/Residual
         │                    │
         │                    ├──► [3. Waste & Anomaly Detection]
         │                    │     • Isolation Forest + Timetable + PIR/Flow Telemetry
         │                    │     • Generates Staff-Confirmable Alerts
         │                    │
         │                    ├──► [4. Next-Day Demand Forecasting]
         │                    │     • Seasonal Naive, Random Forest, LightGBM + Open-Meteo
         │                    │
         │                    └──► [5. Solar & Tariff Optimisation]
         │                          • pvlib Solar Profile + Google OR-Tools CP-SAT
         │                          • Outputs Advisory Operating Windows (No Auto-Control)
         │
         └──► Isolated Ground Truth (actual_power_w)
                    └──► POST /api/v1/ingest/ground-truth
                               │
                               ▼
                    [6. Validation Service] (Offline / Post-Inference Only)
                      • Compares NILM Predictions vs. Ground Truth
                      • Reports MAE, NEE, Event Precision/Recall/F1, Residual %
```

### Four Core Scientific Rules Enforced by the System
1. **Aggregate-Only Inference**: During prediction, NILM models receive **only** the building's main aggregate meter reading—never submeter ground truth.
2. **Explicit Unknown / Residual Energy**: Unexplained power (`aggregate - sum(predicted_categories)`) is preserved as `residual_w` rather than forced into known appliances.
3. **Evidence-Backed Alerts**: The system never claims a room is *empty* without occupancy/PIR telemetry, and never claims a pump is *running dry* without water-flow/level telemetry.
4. **Advisory-Only Scheduling**: OR-Tools recommends when to run flexible loads like `Water Pump A`; it never directly switches real campus hardware.

---

## 2. How Each Component Works

| Component | Location | What It Does |
| :--- | :--- | :--- |
| **Digital Campus Simulator** | `digital_campus_simulator/` | Simulates 4 campus buildings (`Academic Block`, `Computer Laboratory`, `Library`, `Hostel`), 40 appliances, rooftop solar, tariffs, and fault scenarios (`ac_after_hours`, `pump_abnormal`). |
| **FastAPI Backend** | `backend/app/` | Exposes REST APIs (`/api/v1/ingest/*`, `/buildings/*`, `/alerts/*`, `/optimisation/*`, `/twin/*`), validates payloads with Pydantic, and persists to SQLite (`campus_energy.db`) or PostgreSQL (`db/schema.sql`). |
| **NILM Engine** | `backend/ml/nilm/` | **Threshold** (step baseline), **FHMM** (KMeans-learned states + background states), and **Seq2Point** (PyTorch 1D-CNN with mini-batching & early stopping). |
| **Evaluation Service** | `backend/ml/evaluation/` | Aligns predictions with isolated ground truth by timestamp and computes **MAE**, **NEE**, **Standby-Aware Event Precision/Recall/F1**, **Energy Explained %**, **Residual %**, and **False-Positive Absent W**. |
| **Waste Detector** | `backend/ml/anomaly/detector.py` | Runs `IsolationForest` + rule/telemetry fusion for 5 anomalies: `after_hours_ac`, `after_hours_lighting`, `abnormal_pump_runtime`, `unexpected_night_baseload`, and `sudden_consumption_spike`. |
| **Demand Forecaster** | `backend/ml/forecasting/` | Compares **Seasonal Naive**, **Random Forest**, and **LightGBM** on chronological splits using lagged kWh, calendar features, Open-Meteo temperature, and `pvlib` solar irradiance, reporting **MAE**, **RMSE**, and **WAPE**. |
| **Solar Optimiser** | `backend/ml/optimisation/scheduler.py` | Uses **Google OR-Tools** (`cp_model` CP-SAT) to minimise net grid electricity cost subject to run duration, permitted hours, contiguous block, and building capacity constraints. |
| **Dashboard & 3D Twin** | `frontend/src/` | React + TypeScript + Tailwind + Recharts + lazy-loaded Three.js 3D campus (`CampusEnvironment`, `CampusBuildingBuilder`, `ApplianceModels`). |

---

## 3. How to Start & Operate the Website (`http://localhost:5173`)

### Starting the Servers (Two PowerShell Terminals)
**Terminal 1 — Backend (`http://127.0.0.1:8000`):**
```powershell
cd d:\Development\Projects\campus-energy-intelligence\backend
.\.venv\Scripts\python.exe -m uvicorn app.main:app --port 8000
```
**Terminal 2 — Frontend (`http://localhost:5173`):**
```powershell
cd d:\Development\Projects\campus-energy-intelligence\frontend
npm.cmd run dev -- --host 0.0.0.0
```

### Top Header Controls
- **Source Dropdown (`Simulated` | `COMBED` | `Real / Hybrid`)**:
  - Choose `Simulated` to view the live 4-building Digital Campus Simulator.
  - Choose `COMBED` (with Building = `Academic Block`) to view the real IIITD COMBED public dataset.
- **Building Dropdown**: Switches between `Academic Block`, `Computer Laboratory`, `Library`, and `Hostel`.

### How to Use Each Tab
1. **Overview**: Shows 4 KPI cards (**Total Building Power**, **Solar Availability**, **Net Grid Import**, **Recent Window Energy**) and the **Aggregate Main Meter Load** chart.
2. **Appliance Monitoring**: Shows the stacked NILM power breakdown (`AC`, `Lab`, `Pump`, `Lighting`, `Residual`).
3. **Ground-Truth Validation**: Shows **Overall MAE**, **Energy Explained %**, **Residual %**, and the **Actual Ground Truth vs. NILM Predicted** bar chart.
4. **Waste Detection**: Lists detected anomalies with **Severity**, **Confidence**, **Time Range**, and **Verification Action**. Click **Confirm** or **Reject** to update alert status.
5. **Demand Forecasting**: Shows **LightGBM MAE / RMSE / WAPE** vs. **Seasonal Naive WAPE** and the **Prediction vs. Actual** line chart (select `COMBED` + `Academic Block` for the 168-hour dataset).
6. **Solar Optimisation**: Set **Pump Run (hrs)** (e.g., `2`) and click **Optimise Water Pump A** to see the recommended window (`12:00 – 14:00`), solar availability, estimated savings (`₹`), and hourly solar vs. tariff chart.
7. **Experiment Results**: Displays saved offline benchmark tables from `backend/experiments/results/` (COMBED NILM & Forecasting metrics).
8. **3D Digital Twin**:
   - **Navigation**: Click any building in 3D or the right sidebar → use **All Floors / GF / 1F** buttons → click a **Room** → click an **Appliance**. Click **Campus Overview** to zoom back out.
   - **Camera Presets & Lighting**: Click **Top-Down**, **Cinematic**, **Campus Overview**, or toggle **Day Mode / Night Mode** (lights up streetlights and building windows).
   - **Turn an Appliance ON/OFF**: Make sure **Ground Truth** is selected in the right panel → select Building → Room → Appliance → click **Toggle OFF in Simulator** or **Toggle ON in Simulator**.
   - **Edit Appliance Power (kW)**: In the same Appliance panel, type a new number in the **kW** input box and click **Save Power (kW)**.
   - **Visual Modes**:
     - `Normal`: Architectural materials & spinning ON fans.
     - `Heatmap`: Colors buildings/rooms/appliances green → yellow → orange → red by kW load.
     - `Status`: Green (`ON`), Slate (`OFF`), Orange (`Warning`), Red (`Critical`).
     - `Waste`: Highlights alerted buildings/rooms in pulsing red; click **+ Simulate Waste** to inject an after-hours AC fault or **Clear Alerts** to reset.
     - `Flow`: Shows animated energy particles from the central hub to each building (gold = solar-dominant, cyan = grid import).
   - **NILM Estimates Toggle**: Click **NILM Estimates** at the top of the right panel to inspect aggregate-only NILM category predictions (`AC`, `Lighting`, `Lab`, `Pump`, `Residual`) at any time.

---

## 4. 5–7 Minute Hackathon Jury Demonstration Script

| Time | What to Show on Screen | What to Explain to the Jury |
| :--- | :--- | :--- |
| **0:00 – 1:00** | **3D Digital Twin** (`Campus Overview`, `Day/Night`, `Cinematic`) | *"We built a 4-building campus digital twin (`Academic Block`, `Computer Lab`, `Library`, `Hostel`) with rooftop solar. Each building has only **one** main aggregate smart meter."* |
| **1:00 – 2:15** | **3D Twin → `NILM Estimates` toggle** + **Appliance Monitoring** & **Ground-Truth Validation** tabs | *"Using NILM (Threshold, FHMM, and PyTorch Seq2Point), we disaggregate the single main meter into AC, Lighting, Lab, Pump, and explicit Unknown/Residual load—without leaking ground truth into inference. On the real IIITD COMBED dataset, our improved Seq2Point reduced overall MAE by 77.6% (`3055 W` → `683 W`)."* |
| **2:15 – 3:30** | **3D Twin → `Waste` mode → `+ Simulate Waste`** → **Waste Detection** tab | *"When an AC runs after hours, aggregate power spikes, NILM attributes it to AC, and our Isolation Forest + rule engine flags an alert with severity, confidence, and evidence—and never claims a room is empty unless occupancy telemetry confirms it."* |
| **3:30 – 4:30** | **3D Twin → `Academic Block` → `Classroom 1` → `Split AC` → `Toggle OFF` & `Save Power`** | *"In the 3D Twin we can interactively edit appliance rated power or toggle appliances ON/OFF in the simulator and immediately see the aggregate meter, ground truth, and 3D scene respond."* |
| **4:30 – 5:30** | **Demand Forecasting** tab (`COMBED` + `Academic Block`) & **Experiment Results** tab | *"For next-day planning, LightGBM forecasts hourly demand with `17.97%` WAPE—a `10.63` percentage-point improvement over the `28.60%` Seasonal Naive baseline."* |
| **5:30 – 6:30** | **Solar Optimisation** tab → **Optimise Water Pump A** + **3D Twin `Flow` mode** | *"Finally, Google OR-Tools combines `pvlib` rooftop solar forecasts and time-of-use tariffs to recommend running heavy loads like Water Pump A during peak solar hours (`12:00 – 14:00`), cutting grid import and saving ₹24/day—strictly advisory with zero automatic hardware control."* |

---

## 5. Quick Answers to Likely Jury Questions
- **"How do you prove you aren't just dividing total power by fixed percentages?"**  
  Our inference service (`ml/nilm/inference_service.py`) runs real `Threshold`, `FHMM`, and `PyTorch Seq2Point` models on aggregate sequences only, preserves an explicit `unknown_residual` category, and is benchmarked on the public **IIITD COMBED** dataset.
- **"How do you prevent ground-truth leakage?"**  
  Aggregate readings and ground-truth submeter readings are stored in separate database tables (`aggregate_meter_readings` vs. `ground_truth_submeter_readings`), and `inference_service.py` has zero imports or queries to ground truth.
- **"What if a building doesn't have occupancy or water-flow sensors?"**  
  Our anomaly detector checks `has_occupancy_telemetry` and `has_water_telemetry` before wording alerts—never making unsupported empty-room or dry-running claims from electrical data alone.
