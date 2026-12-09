"""
Energy Waste & Anomaly Detection Engine.
Implements 5 detectors:
1. After-hours AC detection
2. After-hours lighting detection
3. Extended pump runtime detection
4. Unexpected night base-load detection
5. Sudden consumption increase detection

Critical Rules:
- Never claim a room is empty from electrical data alone.
- Never claim confirmed pump dry-running from aggregate electrical data alone.
"""

from __future__ import annotations

from datetime import time
from typing import Any, Dict, List, Optional

import numpy as np
import pandas as pd
from sklearn.ensemble import IsolationForest


def _is_after_hours(ts: pd.Timestamp, open_t: time, close_t: time, approved_event: bool) -> bool:
    if approved_event:
        return False
    t = ts.time()
    if open_t <= close_t:
        return t < open_t or t > close_t
    return close_t < t < open_t


def detect_waste_alerts(
    nilm_df: pd.DataFrame,
    open_time: time = time(9, 0),
    close_time: time = time(18, 0),
    approved_evening_event: bool = False,
    context_df: Optional[pd.DataFrame] = None,
    expected_pump_max_mins: float = 120.0,
    night_baseload_threshold_w: float = 1200.0,
) -> List[Dict[str, Any]]:
    """
    `nilm_df` columns: ['ts', 'ac_w', 'lighting_w', 'lab_w', 'pump_w'] (optional 'residual_w')
    `context_df` optional columns: ['ts', 'occupancy_count', 'pir_active', 'water_flow_lpm', 'water_level_pct']
    """
    if nilm_df.empty:
        return []

    df = nilm_df.copy()
    df["ts"] = pd.to_datetime(df["ts"])
    df = df.sort_values("ts").reset_index(drop=True)
    if "residual_w" not in df.columns:
        df["residual_w"] = 0.0
    df["total_est_w"] = df["ac_w"] + df["lighting_w"] + df["lab_w"] + df["pump_w"] + df["residual_w"]

    if context_df is not None and not context_df.empty:
        ctx = context_df.copy()
        ctx["ts"] = pd.to_datetime(ctx["ts"])
        df = pd.merge_asof(df, ctx.sort_values("ts"), on="ts", direction="nearest")
    else:
        df["occupancy_count"] = np.nan
        df["pir_active"] = np.nan
        df["water_flow_lpm"] = np.nan
        df["water_level_pct"] = np.nan

    features = pd.DataFrame(
        {
            "hour": df["ts"].dt.hour,
            "ac_w": df["ac_w"],
            "lighting_w": df["lighting_w"],
            "pump_w": df["pump_w"],
            "total_est_w": df["total_est_w"],
        }
    )
    iso = IsolationForest(contamination=0.05, random_state=42)
    df["iso_anomaly"] = iso.fit_predict(features) == -1

    alerts: List[Dict[str, Any]] = []
    after_hours_mask = df["ts"].apply(lambda x: _is_after_hours(x, open_time, close_time, approved_evening_event))

    # 1. After-hours AC detection
    ac_after = df[after_hours_mask & (df["ac_w"] >= 500.0)]
    if not ac_after.empty:
        first_row = ac_after.iloc[0]
        last_row = ac_after.iloc[-1]
        has_occ = pd.notna(first_row.get("occupancy_count")) or pd.notna(first_row.get("pir_active"))
        occ_empty = bool(
            (pd.notna(first_row.get("occupancy_count")) and first_row["occupancy_count"] == 0)
            or (pd.notna(first_row.get("pir_active")) and not bool(first_row["pir_active"]))
        )
        title = (
            "AC operating in unoccupied room after hours"
            if (has_occ and occ_empty)
            else "Possible AC operation after college hours"
        )
        est_kw = round(float(ac_after["ac_w"].mean()) / 1000.0, 2)
        est_kwh = round(est_kw * max(len(ac_after) * 0.25, 0.5), 2)
        alerts.append(
            {
                "detected_at": first_row["ts"].to_pydatetime(),
                "time_range_start": first_row["ts"].to_pydatetime(),
                "time_range_end": last_row["ts"].to_pydatetime(),
                "alert_type": "after_hours_ac",
                "severity": "high" if est_kw >= 2.0 else "medium",
                "confidence": "high" if has_occ else "medium",
                "category": "ac",
                "issue_title": title,
                "estimated_power_kw": est_kw,
                "estimated_extra_kwh": est_kwh,
                "has_occupancy_telemetry": has_occ,
                "has_water_telemetry": False,
                "evidence": {
                    "after_hours": True,
                    "open_time": open_time.strftime("%H:%M"),
                    "close_time": close_time.strftime("%H:%M"),
                    "occupancy_count": None if pd.isna(first_row.get("occupancy_count")) else int(first_row["occupancy_count"]),
                    "pir_active": None if pd.isna(first_row.get("pir_active")) else bool(first_row["pir_active"]),
                    "isolation_forest_flagged": bool(ac_after["iso_anomaly"].any()),
                },
                "suggested_action": "Verify HVAC operating status and shut down if unoccupied",
            }
        )

    # 2. After-hours Lighting detection
    light_after = df[after_hours_mask & (df["lighting_w"] >= 250.0)]
    if not light_after.empty:
        first_row = light_after.iloc[0]
        last_row = light_after.iloc[-1]
        has_occ = pd.notna(first_row.get("occupancy_count")) or pd.notna(first_row.get("pir_active"))
        occ_empty = bool(
            (pd.notna(first_row.get("occupancy_count")) and first_row["occupancy_count"] == 0)
            or (pd.notna(first_row.get("pir_active")) and not bool(first_row["pir_active"]))
        )
        title = (
            "Lighting active in unoccupied space after hours"
            if (has_occ and occ_empty)
            else "Possible after-hours lighting activity"
        )
        est_kw = round(float(light_after["lighting_w"].mean()) / 1000.0, 2)
        alerts.append(
            {
                "detected_at": first_row["ts"].to_pydatetime(),
                "time_range_start": first_row["ts"].to_pydatetime(),
                "time_range_end": last_row["ts"].to_pydatetime(),
                "alert_type": "after_hours_lighting",
                "severity": "medium",
                "confidence": "high" if has_occ else "medium",
                "category": "lighting",
                "issue_title": title,
                "estimated_power_kw": est_kw,
                "estimated_extra_kwh": round(est_kw * max(len(light_after) * 0.25, 0.5), 2),
                "has_occupancy_telemetry": has_occ,
                "has_water_telemetry": False,
                "evidence": {
                    "after_hours": True,
                    "occupancy_count": None if pd.isna(first_row.get("occupancy_count")) else int(first_row["occupancy_count"]),
                    "pir_active": None if pd.isna(first_row.get("pir_active")) else bool(first_row["pir_active"]),
                },
                "suggested_action": "Check lighting circuit schedule and occupancy status",
            }
        )

    # 3. Extended Pump Runtime detection
    pump_on = df[df["pump_w"] >= 400.0]
    if len(pump_on) >= 2:
        dt_mins = max(
            (pump_on["ts"].iloc[-1] - pump_on["ts"].iloc[0]).total_seconds() / 60.0,
            float(len(pump_on)),
        )
        if dt_mins > expected_pump_max_mins or bool(pump_on["iso_anomaly"].any()):
            first_row = pump_on.iloc[0]
            last_row = pump_on.iloc[-1]
            has_water = pd.notna(last_row.get("water_flow_lpm")) or pd.notna(last_row.get("water_level_pct"))
            zero_flow = bool(pd.notna(last_row.get("water_flow_lpm")) and float(last_row["water_flow_lpm"]) <= 0.5)
            title = (
                "Abnormal pump operation with zero-flow telemetry (possible dry-running)"
                if (has_water and zero_flow)
                else "Abnormal pump-operation alert (extended duration)"
            )
            est_kw = round(float(pump_on["pump_w"].mean()) / 1000.0, 2)
            alerts.append(
                {
                    "detected_at": last_row["ts"].to_pydatetime(),
                    "time_range_start": first_row["ts"].to_pydatetime(),
                    "time_range_end": last_row["ts"].to_pydatetime(),
                    "alert_type": "abnormal_pump_runtime",
                    "severity": "high" if (has_water and zero_flow) or dt_mins > expected_pump_max_mins * 1.5 else "medium",
                    "confidence": "high" if has_water else "medium",
                    "category": "water_pump",
                    "issue_title": title,
                    "estimated_power_kw": est_kw,
                    "estimated_extra_kwh": round(est_kw * (dt_mins / 60.0), 2),
                    "has_occupancy_telemetry": False,
                    "has_water_telemetry": has_water,
                    "evidence": {
                        "observed_duration_mins": round(dt_mins, 1),
                        "baseline_max_mins": expected_pump_max_mins,
                        "water_flow_lpm": None if pd.isna(last_row.get("water_flow_lpm")) else float(last_row["water_flow_lpm"]),
                        "water_level_pct": None if pd.isna(last_row.get("water_level_pct")) else float(last_row["water_level_pct"]),
                    },
                    "suggested_action": "Inspect pump runtime, water flow, and tank level sensors",
                }
            )

    # 4. Unexpected Night Base-Load detection (00:00 - 05:00)
    night_mask = df["ts"].dt.hour.between(0, 5)
    night_high = df[night_mask & (df["total_est_w"] >= night_baseload_threshold_w)]
    if len(night_high) >= 2 and not approved_evening_event:
        first_row = night_high.iloc[0]
        last_row = night_high.iloc[-1]
        est_kw = round(float(night_high["total_est_w"].mean()) / 1000.0, 2)
        alerts.append(
            {
                "detected_at": first_row["ts"].to_pydatetime(),
                "time_range_start": first_row["ts"].to_pydatetime(),
                "time_range_end": last_row["ts"].to_pydatetime(),
                "alert_type": "unexpected_night_baseload",
                "severity": "medium",
                "confidence": "medium",
                "category": "residual",
                "issue_title": "Unexpected overnight base-load consumption",
                "estimated_power_kw": est_kw,
                "estimated_extra_kwh": round(est_kw * max(len(night_high) * 0.25, 0.5), 2),
                "has_occupancy_telemetry": False,
                "has_water_telemetry": False,
                "evidence": {
                    "night_window": "00:00-05:00",
                    "threshold_w": night_baseload_threshold_w,
                    "observed_avg_w": round(float(night_high["total_est_w"].mean()), 1),
                },
                "suggested_action": "Audit standby equipment, UPS, and security/corridor circuits left overnight",
            }
        )

    # 5. Sudden Consumption Increase detection (rolling baseline z-score / step jump)
    if len(df) >= 6:
        baseline_med = float(df["total_est_w"].median())
        mad = float(np.median(np.abs(df["total_est_w"] - baseline_med))) or 100.0
        z_scores = (df["total_est_w"] - baseline_med) / (1.4826 * mad)
        spikes = df[(z_scores >= 3.5) & (df["total_est_w"] >= baseline_med + 1500.0)]
        if not spikes.empty:
            first_row = spikes.iloc[0]
            last_row = spikes.iloc[-1]
            est_kw = round(float(spikes["total_est_w"].max()) / 1000.0, 2)
            alerts.append(
                {
                    "detected_at": first_row["ts"].to_pydatetime(),
                    "time_range_start": first_row["ts"].to_pydatetime(),
                    "time_range_end": last_row["ts"].to_pydatetime(),
                    "alert_type": "sudden_consumption_spike",
                    "severity": "high" if est_kw >= 5.0 else "medium",
                    "confidence": "high",
                    "category": "lab_equipment" if float(spikes["lab_w"].mean()) >= float(spikes["ac_w"].mean()) else "ac",
                    "issue_title": "Sudden consumption increase above building baseline",
                    "estimated_power_kw": est_kw,
                    "estimated_extra_kwh": round((est_kw - baseline_med / 1000.0) * max(len(spikes) * 0.25, 0.25), 2),
                    "has_occupancy_telemetry": False,
                    "has_water_telemetry": False,
                    "evidence": {
                        "baseline_median_w": round(baseline_med, 1),
                        "peak_observed_w": round(float(spikes["total_est_w"].max()), 1),
                        "max_robust_z": round(float(z_scores.loc[spikes.index].max()), 2),
                    },
                    "suggested_action": "Verify whether heavy equipment startup or fault caused the sudden load jump",
                }
            )

    return alerts
