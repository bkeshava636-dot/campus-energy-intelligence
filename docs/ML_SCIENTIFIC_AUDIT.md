# ML Scientific Audit — Campus Energy Intelligence

**Audit Scope:** Independent scientific audit of the IIITD COMBED Academic Block NILM and Forecasting experiments (`docs/NILM_EXPERIMENT_RESULTS.md`, `docs/FORECAST_EXPERIMENT_RESULTS.md`, `backend/experiments/results/`).

---

## 1. Executive Verdict: Hackathon Suitability
**Yes — suitable for a hackathon demonstration with explicit caveats**, provided the team presents the COMBED findings transparently:
- **Forecasting** is methodologically sound for a 1-month summer proof-of-concept (`LightGBM` WAPE `17.97%` vs `Seasonal Naive` `28.60%`).
- **NILM** demonstrates real aggregate-only inference and honest residual preservation, **but** COMBED's partial submetering (47.06% of total building mains) causes FHMM to absorb unmetered load into `ac`, and `Event F1 = 1.0` on lighting/lab is an artifact of a `200 W` threshold below standby power. These limitations must be stated clearly rather than hidden.

---

## 2. Dataset Audit (IIITD COMBED — Academic Block)

| Property | Observed Value |
| :--- | :--- |
| **Date Coverage** | `2014-06-02 07:56:00+00:00` → `2014-07-01 03:59:30+00:00` (~28.8 days) |
| **Sampling Interval** | `30s` uniform grid (`83,048` expected slots; `83,048` present after `ffill(limit=2)` = `0.00%` missing) |
| **Aggregate Channel** | `Building Total Mains/0/Power.csv` (mean `26,956.3 W`, median `23,844.2 W`, max `58,734.1 W`) |
| **Available Target Categories** | `ac` (`AHU/0,1,2,5`: mean `8,633.6 W`), `lighting` (`Light/3`: mean `2,173.3 W`), `lab_equipment` (`UPS Sockets/3`: mean `1,879.1 W`) |
| **Unavailable Target Category** | `water_pump` (**not present** in COMBED Academic Block; not fabricated) |
| **Unmapped / Residual Channels** | `Lifts/0`, `Power/3`, `Power Sockets/3`, plus unmetered Floors 1, 2, 4, 5 |
| **Ground-Truth Sum vs. Mains** | `12,686.0 W / 26,956.3 W` = **`47.06%`** of total building power |

---

## 3. NILM Audit

### 3.1 Inference Isolation & Split Integrity
- **Aggregate-only inference:** Verified. `model.predict(agg_test["total_power_w"].to_numpy())` receives only the 1D aggregate array.
- **Ground-truth isolation:** Verified. `gt_train` is used only in `model.fit()`, and `gt_test` only in `evaluate_nilm()`.
- **Chronological split:** Verified (`70%` train = `58,133` samples; `30%` test = `24,915` samples; comparable evaluation period across all 3 models).
- **Minor preprocessing boundary note:** `load_iiitd_combed_building` runs `resample("30s").mean().ffill(limit=2)` before `chronological_split`, which can forward-fill up to 60 seconds across the train/test boundary (negligible impact on 24,915 samples, but should be split-first in strict protocols).

### 3.2 Metric Correctness & Root-Cause Findings (Phase 1 vs. Phase 2 Resolution)
1. **MAE & NEE:** Formulas in `ml/evaluation/metrics.py` are mathematically correct.
2. **Residual Energy:** `compute_residual` (`max(0, aggregate_w - sum(predicted_categories))`) is consistent.
3. **FHMM Background Absorption (Resolved in Phase 2):**
   - *Phase 1 finding:* Without an explicit background state, FHMM absorbed unmetered load into `ac` (`6,511.57 W` MAE) and predicted `733.5 W` on absent `water_pump`.
   - *Phase 2 resolution:* Adding learned `background_states` and zeroing absent categories reduced FHMM overall MAE from `2,628.70 W` to `1,113.55 W`, raised residual preservation to `56.45%`, and eliminated `water_pump` false positives (`0.0 W`).
4. **Trivial Event F1 = 1.0 (Resolved in Phase 2):**
   - *Phase 1 finding:* Always-ON circuits (`lighting min 521.1 W`, `lab min 1,210.5 W`) scored `F1 = 1.0` under a static `200 W` threshold.
   - *Phase 2 resolution:* Replaced with standby-relative active thresholds (`1,628.7 W` for lighting, `1,723.1 W` for lab) and explicit Precision/Recall/F1 reporting.
5. **Seq2Point Convergence (Resolved in Phase 2):**
   - *Phase 1 finding:* Full-batch 15-epoch training + `AdaptiveAvgPool1d(1)` yielded `3,055.13 W` overall MAE and `lab_equipment F1 = 0.0`.
   - *Phase 2 resolution:* Mini-batch `DataLoader(256)`, `Flatten()` temporal preservation, and chronological validation early stopping reduced overall MAE to `683.24 W` (`lab_equipment MAE = 138.36 W`, `F1 = 0.7632`).
6. **Signatures vs. Operating Patterns:**
   - `Threshold` and `FHMM` match instantaneous power magnitudes rather than temporal appliance signatures; with 52.94% unmodeled building load, magnitude matching conflates background load with AC.

---

## 4. Forecasting Audit

### 4.1 Methodological Verification
- **Chronological split:** Verified (`525` train hours: `2014-06-02 07:00` → `2014-06-24 03:00`; `168` test hours: `2014-06-24 04:00` → `2014-07-01 03:00`).
- **Energy units:** `Power.csv` (Watts) → `resample("1h").mean() / 1000.0` = hourly mean kW = **kWh** over a 1-hour interval. Mathematically exact.
- **Feature leakage:** `lag_24h`, `lag_168h`, and `rolling_24h_mean` (`shift(1)`) are strictly backward-looking. No future-target leakage.
- **Baseline fairness:** `SeasonalNaive` (`lag_168h`) is a fair same-hour-last-week baseline; `RandomForest` (`18.05%` WAPE) and `LightGBM` (`17.97%` WAPE) both outperform it (`28.60%` WAPE).
- **MAE, RMSE, WAPE:** Verified exact in `ml/evaluation/metrics.py`.

### 4.2 Limitations & Horizon Nuance
1. **Rolling vs. Multi-Day Horizon:** In the 168-hour test set, `lag_24h` and `rolling_24h_mean` use actual observed kWh up to 1–24 hours prior to each test hour (valid for **next-day 24h forecasting**, not 7-day recursive forecasting).
2. **Next-Day `rolling_24h_mean` & Weather:** `predict_next_day_24h()` holds `rolling_24h_mean` constant across the 24 future hours and defaults `temp_c` to `26.0 °C` (no 2014 weather data).
3. **Sample Sufficiency:** `525` training hours (~21.9 days in June) + `168` test hours (7 days) is sufficient for an initial benchmark, **insufficient** to claim seasonal, holiday, or academic-calendar generalisation.
