# Energy Waste & Anomaly Detection

## Implemented Detectors (`backend/ml/anomaly/detector.py`)
1. **After-Hours AC (`after_hours_ac`)**: Flags AC load `>= 500 W` outside building `open_time`–`close_time` (when no approved evening event).
2. **After-Hours Lighting (`after_hours_lighting`)**: Flags lighting load `>= 250 W` outside operating hours.
3. **Extended Pump Runtime (`abnormal_pump_runtime`)**: Flags pump operation exceeding baseline runtime or flagged by `IsolationForest`.
4. **Unexpected Night Base-Load (`unexpected_night_baseload`)**: Flags sustained overnight consumption (`00:00–05:00`) above threshold.
5. **Sudden Consumption Increase (`sudden_consumption_spike`)**: Detects robust z-score (`>= 3.5`) step jumps above building median load.

## Alert Schema & Guardrails
Every alert includes `alert_type`, `severity` (`low`/`medium`/`high`), `confidence` (`low`/`medium`/`high`), `time_range_start`, `time_range_end`, `estimated_power_kw`, `estimated_extra_kwh`, `evidence` JSON, and `suggested_action`.

- **Occupancy Guardrail**: Without `occupancy_count` or `pir_active` telemetry, alerts never claim a room is empty (phrased as *"Possible AC/lighting operation after hours"*).
- **Pump Dry-Running Guardrail**: Without `water_flow_lpm` or `water_level_pct` telemetry, alerts never claim confirmed dry-running (phrased as *"Abnormal pump-operation alert (extended duration)"*).
