# Digital Campus Simulator

**Project:** Campus Energy Intelligence – AI-Powered Energy Monitoring & Optimisation  
**Component:** Section 9 – Digital Campus Simulator (Synthetic Data Foundation)

---

## 1. Purpose & Architectural Role

The Digital Campus Simulator is the synthetic data-generation foundation for the Campus Energy Intelligence platform. It models a virtual college campus with four independent buildings and produces realistic, configurable, reproducible electricity consumption, rooftop solar generation, illustrative electricity tariffs, and scenario metadata.

### Fundamental Data Separation Principle

```
Individual Appliance Consumption (Ground Truth) ──┐
                                                  ├──► Aggregate Building Meter (NILM Inference Input)
Background / Unknown Load ────────────────────────┘
```

- **Aggregate Meter Data (`aggregate_meter_data.csv`)** is the **only** electrical input intended for future NILM inference models. It never contains individual appliance columns.
- **Appliance Ground Truth (`appliance_ground_truth.csv`)** is stored separately for future NILM training, validation, and accuracy evaluation.
- All generated datasets are explicitly labelled as **synthetic**.

---

## 2. Project Structure

```
campus_energy_simulator/
├── app.py                          # Interactive Streamlit simulator UI
├── requirements.txt                # Python dependencies
├── README.md                       # Setup, usage, and integration guide
├── DATASET_SCHEMA.md               # Complete schema & units documentation
├── simulator/
│   ├── __init__.py
│   ├── config.py                   # Campus, building, appliance, solar, tariff models
│   ├── schedules.py                # Vectorised weekday/weekend/duty-cycle schedule engine
│   ├── appliances.py               # Category-specific appliance power & energy simulation
│   ├── background_load.py          # Independent background/residual load generator
│   ├── meter.py                    # Aggregate building meter engine
│   ├── scenarios.py                # Scenarios A–F + optional synthetic pump telemetry
│   ├── solar.py                    # Rooftop solar PV generation engine
│   ├── tariff.py                   # Time-of-use illustrative tariff engine
│   ├── engine.py                   # Live/replay DigitalCampusSimulator & window runner
│   ├── historical.py               # Chunked vectorised 30/45/60-day batch generator
│   └── exporter.py                 # Independent CSV/JSON exporters & leakage guard
└── tests/
    ├── __init__.py
    └── test_simulator.py           # Automated pytest verification suite
```

---

## 3. Installation & Launch

```powershell
# Create and activate virtual environment (if not already created)
python -m venv .venv
.\.venv\Scripts\Activate.ps1

# Install dependencies
pip install -r requirements.txt

# Run automated tests
pytest -v

# Launch the interactive simulator UI
streamlit run app.py
```

---

## 4. Operating Features

1. **Campus Overview**: Monitor all four virtual buildings (`academic_block`, `computer_lab`, `library`, `hostel`), total campus power, solar output, and active scenarios.
2. **Building Configuration**: Edit background loads, modify rated power and operating windows of appliances, or add new appliance groups.
3. **Live / Replay Simulation**: Start, pause, resume, reset, and step-advance the simulation clock at configurable 1–30 second sampling intervals.
4. **Appliance Ground Truth**: Inspect individual appliance ON/OFF states and power profiles (clearly separated from aggregate meter inputs).
5. **Scenario Controls**: Inject Scenarios A–F (after-hours AC, long pump operation with optional water-flow telemetry, unexpected overnight load, increased lab activity, weekend operation).
6. **Solar & Tariff**: Configure rooftop solar capacity/cloud variability and illustrative ₹/kWh tariff periods.
7. **Historical Data Generator**: Generate 30, 45, or 60 days of reproducible, chunk-streamed CSV datasets with a configurable random seed.

---

## 5. How Future Modules Should Consume Exports

- **Future NILM Engine**: Read **only** `aggregate_meter_data.csv` during inference. Use `appliance_ground_truth.csv` strictly for supervised training and post-inference evaluation (MAE, F1, energy explained).
- **Future Anomaly Detection**: Combine NILM estimates (or aggregate patterns during dev), `scenario_metadata.csv` (for evaluation), and `pump_telemetry_data.csv` (when pump dry-run telemetry is present).
- **Future Forecasting & Optimisation**: Join `aggregate_meter_data.csv`, `solar_generation_data.csv`, and `electricity_tariff_data.csv` on `timestamp` (and `building_id` where applicable).
