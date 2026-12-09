# ML Improvement Plan — Campus Energy Intelligence

Based on the findings in [ML_SCIENTIFIC_AUDIT.md](ML_SCIENTIFIC_AUDIT.md), this plan prioritises **reproducibility** and **scientifically valid evaluation** before model complexity.

---

## 1. NILM Improvements

| Priority | Experiment / Fix | Scientific Rationale |
| :---: | :--- | :--- |
| **1** | **Exclude absent categories from `FhmmNilmModel` & add explicit Background/Residual state** | Currently `water_pump` (`[0, 1000]`) remains active even when absent in COMBED, and FHMM absorbs 52.94% unmetered load into `ac`. Adding a learned background state (`agg - sum(known_gt)`) prevents AC over-prediction. |
| **2** | **Floor-3 / Metered-Subset Disaggregation Experiment on COMBED** | Sum only the submetered COMBED channels (`AHU + Light/3 + UPS Sockets/3`) as a clean synthetic aggregate to benchmark pure disaggregation accuracy separately from whole-building unmodeled load. |
| **3** | **Fix Event F1 Thresholding (Standby-Relative & Step-Change F1)** | Replace static `200 W` with `standby_baseline + 300 W` (or edge-transition F1) so always-on circuits (`min > 500 W`) do not trivially score `F1 = 1.0`. |
| **4** | **Mini-Batched Seq2Point without `AdaptiveAvgPool1d`** | Use `DataLoader(batch_size=256)` for 30–50 epochs and replace global average pooling with flattened conv features (`Flatten()`) so the CNN preserves midpoint temporal localization. |
| **5** | **Split-First Resampling** | Apply `chronological_split` before `ffill` so no forward-fill crosses the train/test boundary. |

---

## 2. Forecasting Improvements

| Priority | Experiment / Fix | Scientific Rationale |
| :---: | :--- | :--- |
| **1** | **True Recursive 24-Hour-Ahead Backtest** | Evaluate `predict_next_day_24h` in a rolling 24-hour origin loop over the 7-day test set (updating `rolling_24h_mean` recursively) so test metrics match production 24h-ahead usage. |
| **2** | **Weather-Coupled Training (Open-Meteo + Simulator)** | Once the Digital Campus Simulator or campus meters provide current-date data, align hourly `temp_c` and `irradiance_wm2` to capture temperature-sensitive AC demand. |
| **3** | **Multi-Month / Holiday Coverage** | Expand evaluation to 60+ days including weekends and holidays once simulator/campus streams are connected. |
