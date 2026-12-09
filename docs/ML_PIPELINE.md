# NILM & ML Pipeline

## Overview
The Non-Intrusive Load Monitoring (NILM) pipeline estimates appliance-category power (`ac`, `lighting`, `lab_equipment`, `water_pump`) and `residual` load using **only** building-level aggregate meter readings (`aggregate_meter_readings`).

## Modules
- **Preprocessing (`backend/ml/nilm/preprocessing.py`)**:
  - `validate_power_dataframe`: validates timestamps, drops duplicates, clamps negative power to `0.0`, reports NaNs and sampling intervals.
  - `align_and_resample`: resamples aggregate and optional ground-truth series to a uniform interval (`10s` default) without leaking ground truth into inference.
  - `chronological_split`: deterministic time-ordered train/test split.
- **COMBED Adapter (`backend/ml/nilm/combed_adapter.py`)**:
  - Maps only genuinely matching channels (`ahu`/`chiller`/`hvac` → `ac`, `light` → `lighting`, `ups`/`lab`/`plug` → `lab_equipment`, `pump` → `water_pump`). Unmapped channels are logged and excluded rather than fabricated.
- **Models (`backend/ml/nilm/models.py`)**:
  - `ThresholdNilmModel`: greedy step-level baseline.
  - `FhmmNilmModel`: KMeans-learned multi-state combinatorial disaggregation with temporal transition smoothing.
  - `Seq2PointNilmModel`: PyTorch 1D-CNN sliding-window model.
  - All models compute `residual_w = max(0, total_power_w - sum(predicted_categories))`.
- **Evaluation (`backend/ml/evaluation/metrics.py`)**:
  - Computes per-category `mae_w`, `normalised_energy_error`, `event_f1`, overall `fraction_energy_explained`, and `residual_fraction`.

## Reproducible CLI Script
```bash
cd backend
python -m scripts.train_eval_nilm --agg path/to/agg.csv --gt path/to/gt.csv --source-type simulated --freq 10s
```
