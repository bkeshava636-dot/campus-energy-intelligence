# Forecasting Experiment Results (COMBED Public Dataset)

**Data Provenance:** `public_dataset` — COMBED (IIIT Delhi, Academic Block Hourly Mains)  
**Sampling Interval:** `1h` (hourly mean kWh from `Building Total Mains/0/Power.csv`)  
**Chronological Split:**
- **Train:** `2014-06-02 07:00:00+00:00` → `2014-06-24 03:00:00+00:00` (`525` hours)
- **Held-Out Test:** `2014-06-24 04:00:00+00:00` → `2014-07-01 03:00:00+00:00` (`168` hours / 7 days)

---

## 1. Held-Out Test Metrics (`backend/experiments/results/forecast_combed_academic_block.json`)

| Model | MAE (kWh) | RMSE (kWh) | WAPE (%) | Improvement vs. Seasonal Naive (WAPE) |
| :--- | :---: | :---: | :---: | :---: |
| **Seasonal Naive (Baseline)** | 7.180 | 9.488 | 28.60% | — |
| **Random Forest** | 4.533 | 5.961 | 18.05% | -10.55 pp |
| **LightGBM** | **4.511** | **5.786** | **17.97%** | **-10.63 pp** |

**Plot:** `backend/experiments/plots/forecast_combed_academic_block.png`

---

## 2. Next-Day 24-Hour Forecast
`predict_next_day_24h` generated the 24-hour LightGBM forecast (`next_day_24h_lightgbm_kwh` in the JSON artifact) following the end of the COMBED series (`2014-07-01`).

---

## 3. Limitations & Remaining Work
1. **Historical Weather Alignment**: COMBED (June 2014) does not include an aligned 2014 weather CSV, so the experiment used calendar and lagged-load features (`temp_c` defaulted to 26.0 °C). Live Open-Meteo weather integration will improve temperature-sensitive AC demand forecasting on current campus/simulator data.
2. **Real-Campus Validation**: Held-out accuracy on the target college campus still depends on simulator/meter data integration.
