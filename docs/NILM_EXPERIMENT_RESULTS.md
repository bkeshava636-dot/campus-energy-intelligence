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
- **Missing Target Category:** `water_pump` (not present in COMBED Academic Block; excluded rather than fabricated).
- **Unmapped Channels (Residual):** `Lifts/0`, `Power/3`, `Power Sockets/3`, and unmetered floors.

---

## 2. Held-Out Test Results (`backend/experiments/results/nilm_combed_academic_block.json`)

| Model | Overall MAE (W) | Energy Explained | Residual / Unclassified | AC MAE (W) / NEE / F1 | Lighting MAE (W) / NEE / F1 | Lab MAE (W) / NEE / F1 |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: |
| **Threshold (Baseline)** | 3000.80 | 72.64% | 28.17% | 7233.91 / 0.7184 / 0.7810 | 1083.21 / 0.2214 / 0.8515 | 685.29 / 0.2862 / 0.8146 |
| **FHMM** | **2628.70** | **79.67%** | **20.96%** | 6511.57 / 0.7097 / 0.7296 | 885.20 / 0.1647 / 1.0000 | **489.34 / 0.2517 / 1.0000** |
| **Seq2Point (15 epochs)** | 3055.13 | 37.22% | 62.93% | 6852.40 / **0.3358** / 0.7296 | **520.02 / 0.0477 / 1.0000** | 1792.97 / 1.0000 / 0.0000 |

**Plot:** `backend/experiments/plots/nilm_combed_academic_block.png`

---

## 3. Limitations & Remaining Work
1. **Partial Submetering in COMBED**: `Light/3` and `UPS Sockets/3` only cover Floor 3, while `Building Total Mains` covers all floors; this inflates apparent AC/building residual error when disaggregating whole-building mains.
2. **Absent `water_pump` Channel**: Water pump evaluation awaits the Digital Campus Simulator or campus submeter telemetry.
3. **Seq2Point Training**: Full-batch 15-epoch training underpredicted `lab_equipment`; mini-batching, learning-rate scheduling, and longer training are recommended for Seq2Point.
