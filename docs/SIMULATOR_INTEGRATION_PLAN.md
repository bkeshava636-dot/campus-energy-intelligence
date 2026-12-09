# Digital Campus Simulator Integration Plan

## 1. Real-Time Data Flow Architecture
```text
Simulator (4 Buildings, 1-30s)
  ├──► POST /api/v1/ingest/aggregate  ──► aggregate_meter_readings
  │                                            │
  │                                            ▼
  │                                 POST /buildings/{code}/nilm/run (NilmInferenceService)
  │                                            │
  │                                            ▼
  │                                 nilm_predictions ──► Dashboard + 3D Twin + Waste Scan
  │
  ├──► POST /api/v1/ingest/ground-truth ──► ground_truth_submeter_readings (ISOLATED)
  │                                            │
  │                                            ▼
  │                                 GET /buildings/{code}/validation (ValidationService)
  │
  └──► POST /api/v1/ingest/context ────► telemetry_context (Occupancy, PIR, Flow, Temp)
```

## 2. 3D Digital Twin Binding (`frontend/src/types/digitalTwin.ts`)
- Hierarchical structure: `CampusTwin > BuildingTwin > FloorTwin > RoomTwin > ApplianceTwin`.
- `buildBuildingTwinState()` derives floor/room/appliance power directly from `overview`, `nilmData`, and `alerts`—never duplicating appliance state.

## 3. Integration Checklist
1. Simulator posts aggregate batches to `/api/v1/ingest/aggregate` (`source_type: "simulated"`).
2. Simulator posts isolated appliance truth to `/api/v1/ingest/ground-truth`.
3. Simulator posts sensor/weather context to `/api/v1/ingest/context`.
4. Trigger `/api/v1/buildings/{code}/nilm/run` and `/api/v1/buildings/{code}/alerts/scan` on each polling/stream tick.
