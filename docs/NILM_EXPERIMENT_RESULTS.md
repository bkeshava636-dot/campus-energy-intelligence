# NILM Experiment Results (COMBED Public Dataset)

**Data Provenance:** `public_dataset` — COMBED (IIIT Delhi, Academic Block)  
**Source URL:** `https://combed.github.io/downloads/combed.zip`  
**Sampling Interval:** `30s` (resampled from raw epoch-ms `Power.csv` channels)  
**Chronological Split:**
- **Train:** `2014-06-02 07:56:00+00:00` → `2014-06-22 12:22:00+00:00` (`58,133` samples)
- **Held-Out Test:** `2014-06-22 12:22:30+00:00` → `2014-07-01 03:59:30+00:00` (`24,915` samples)

---

## 1. Channel Inspection & Honest Label Mapping
- **Aggregate Input:** `Building Total Mains/0/Power.csv` (ONLY input passed to NILM inference).
- **Mapped Ground-Truth Categories:**
  - `ac`: `AHU/0`, `AHU/1`, `AHU/2`, `AHU/5`
  - `lighting`: `Light/3` (Floor 3 lighting circuit only)
  - `lab_equipment`: `UPS Sockets/3` (Floor 3 UPS sockets only)
- **Missing Target Category:** `water_pump` (not present in COMBED Academic Block; excluded from active predictions so `false_positive_absent_w = 0.0 W`).
- **Unmapped Channels (Residual):** `Lifts/0`, `Power/3`, `Power Sockets/3`, and unmetered floors (~52.94% of building mains).

---

## 2. Held-Out Test Results (Phase 2 — Improved Models & Standby-Aware Metrics)
Artifact: `backend/experiments/results/nilm_combed_academic_block.json`

| Model | Overall MAE (W) | Energy Explained | Residual / Unclassified | False-Pos (`water_pump`) | AC MAE / NEE / F1 | Lighting MAE / NEE / F1 | Lab MAE / NEE / F1 |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **Threshold (Baseline)** | 1315.12 | 36.99% | 63.01% | 0.0 W | 1922.79 / 0.1632 / 0.8277 | 1006.06 / 0.3826 / 0.7934 | 1016.50 / 0.5238 / 0.6594 |
| **FHMM (Bg-Aware)** | 1113.55 | 43.55% | 56.45% | 0.0 W | 2215.84 / 0.1581 / 0.7296 | 804.95 / 0.1550 / 0.6529 | 319.88 / 0.0906 / 0.6386 |
| **Seq2Point (Mini-Batch + Early Stop)** | **683.24** | **43.87%** | **56.13%** | **0.0 W** | **1427.31 / 0.1402 / 0.8951** | **484.07 / 0.1243 / 0.8466** | **138.36 / 0.0137 / 0.7632** |

*Standby-relative active thresholds used for Event Precision/Recall/F1:* `ac = 200.0 W`, `lighting = 1628.7 W`, `lab_equipment = 1723.1 W`.

### Visualisations (`backend/experiments/plots/`)
- `nilm_combed_academic_block.png` — Category-wise & overall MAE comparison
- `nilm_ac_actual_vs_pred.png` — Actual vs. predicted AC consumption
- `nilm_lighting_actual_vs_pred.png` — Actual vs. predicted lighting consumption
- `nilm_lab_actual_vs_pred.png` — Actual vs. predicted lab equipment consumption
- `nilm_aggregate_vs_categories_and_residual.png` — Aggregate mains vs. estimated categories & residual load over time

---

## 3. Remaining Limitations
1. **Partial Submetering in COMBED**: `Light/3` and `UPS Sockets/3` cover Floor 3 only, leaving ~53% of whole-building load in the unmodeled residual category.
2. **Absent `water_pump` Channel**: Water pump disaggregation accuracy can only be evaluated once the Digital Campus Simulator or campus pump submeter is connected.
