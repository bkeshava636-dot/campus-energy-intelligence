# Phase 2 — NILM Improvement Results (Before vs. After)

**Dataset:** IIITD COMBED Academic Block (`public_dataset`, `30s` sampling, `58,133` train / `24,915` held-out test)  
**Inference Rule:** Aggregate `Building Total Mains` only; `water_pump` is absent in COMBED and never fabricated.

---

## 1. Before vs. After Comparison

| Model | Metric | Phase 1 (Before) | Phase 2 (After) | Change |
| :--- | :--- | :---: | :---: | :---: |
| **Threshold** | Overall MAE (W) | 3000.80 | **1315.12** | -56.2% |
| | AC MAE (W) | 7233.91 | **1922.79** | -73.4% |
| | Residual Energy (%) | 28.17% | **63.01%** | Honest background offset |
| | False-Pos `water_pump` (W) | — | **0.00 W** | Absent category masked |
| **FHMM** | Overall MAE (W) | 2628.70 | **1113.55** | -57.6% |
| | AC MAE (W) | 6511.57 | **2215.84** | -66.0% |
| | AC NEE | 0.7097 | **0.1581** | -77.7% |
| | Lab Equipment MAE (W) | 489.34 | **319.88** | -34.6% |
| | Residual Energy (%) | 20.96% | **56.45%** | Matches ~53% unmodeled mains |
| | False-Pos `water_pump` (W) | 733.50 | **0.00 W** | Eliminated |
| **Seq2Point** | Overall MAE (W) | 3055.13 | **683.24** | **-77.6%** |
| | AC MAE (W) / NEE | 6852.40 / 0.3358 | **1427.31 / 0.1402** | -79.2% MAE |
| | Lighting MAE (W) | 520.02 | **484.07** | -6.9% |
| | Lab MAE (W) / NEE | 1792.97 / 1.0000 | **138.36 / 0.0137** | -92.3% MAE |
| | Lab Event F1 | 0.0000 | **0.7632** | Fixed collapse |
| | Residual Energy (%) | 62.93% | **56.13%** | Aligned with mains |
| | False-Pos `water_pump` (W) | 0.00 | **0.00 W** | Masked |

---

## 2. Phase 2 Event Precision / Recall / F1 (Standby-Aware Thresholds)

| Category (Threshold) | Threshold (P / R / F1) | FHMM (P / R / F1) | Seq2Point (P / R / F1) |
| :--- | :---: | :---: | :---: |
| `ac` (`200.0 W`) | 1.000 / 0.706 / 0.828 | 0.574 / 1.000 / 0.730 | **0.988 / 0.818 / 0.895** |
| `lighting` (`1628.7 W`) | 0.914 / 0.701 / 0.793 | 0.865 / 0.524 / 0.653 | **0.903 / 0.797 / 0.847** |
| `lab_equipment` (`1723.1 W`) | 0.738 / 0.596 / 0.659 | 0.660 / 0.618 / 0.639 | **0.672 / 0.882 / 0.763** |

---

## 3. Limitations & Remaining Errors
- **AC MAE (`1427.31 W` on Seq2Point)**: Even with background states, ~53% of `Building Total Mains` is unmodeled load (`Lifts`, unmetered floors) whose daytime schedule correlates with `AHU` operation, creating irreducible ambiguity from a single main meter.
- **No `water_pump` Truth in COMBED**: Pump disaggregation remains to be benchmarked once the Digital Campus Simulator streams labelled pump data.
