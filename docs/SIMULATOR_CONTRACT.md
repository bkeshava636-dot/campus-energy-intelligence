# Digital Campus Simulator — Integration Contract

This document defines the exact API and CSV schemas expected from the **Digital Campus Simulator** so it plugs directly into the Campus Energy Intelligence platform without leaking ground-truth labels into inference.

## 1. Virtual Buildings
Expected `building_code` values (pre-seeded in `/api/v1/buildings`):
- `academic_block` (Academic Block)
- `computer_lab` (Computer Laboratory)
- `library` (Library)
- `hostel` (Hostel)

## 2. Target Appliance Categories
- `ac`
- `lighting`
- `lab_equipment`
- `water_pump`
- `residual` (unmodeled background load + noise)

## 3. REST Ingestion Endpoints

### A. Aggregate Meter Readings (Inference Input)
`POST /api/v1/ingest/aggregate`

```json
{
  "source_type": "simulated",
  "readings": [
    {
      "building_code": "computer_lab",
      "ts": "2026-12-09T14:00:00+05:30",
      "total_power_w": 6300.0,
      "energy_kwh": 0.0175
    }
  ]
}
```

### B. Ground-Truth Submeter Readings (Isolated: Training & Validation Only)
`POST /api/v1/ingest/ground-truth`

```json
{
  "source_type": "simulated",
  "readings": [
    {
      "building_code": "computer_lab",
      "ts": "2026-12-09T14:00:00+05:30",
      "category": "ac",
      "actual_power_w": 3000.0
    },
    {
      "building_code": "computer_lab",
      "ts": "2026-12-09T14:00:00+05:30",
      "category": "lighting",
      "actual_power_w": 800.0
    },
    {
      "building_code": "computer_lab",
      "ts": "2026-12-09T14:00:00+05:30",
      "category": "water_pump",
      "actual_power_w": 1000.0
    },
    {
      "building_code": "computer_lab",
      "ts": "2026-12-09T14:00:00+05:30",
      "category": "lab_equipment",
      "actual_power_w": 1500.0
    }
  ]
}
```

### C. Supporting Telemetry Context (Optional Sensors & Weather)
`POST /api/v1/ingest/context`

```json
{
  "source_type": "simulated",
  "readings": [
    {
      "building_code": "computer_lab",
      "ts": "2026-12-09T21:00:00+05:30",
      "occupancy_count": 0,
      "pir_active": false,
      "water_flow_lpm": null,
      "water_level_pct": null,
      "ambient_temp_c": 26.5
    }
  ]
}
```

> **Telemetry Rule**: Leave `occupancy_count` / `pir_active` as `null` when no occupancy sensor is simulated, and `water_flow_lpm` / `water_level_pct` as `null` when no water telemetry is simulated. The anomaly engine checks these fields before making empty-room or dry-running claims.
