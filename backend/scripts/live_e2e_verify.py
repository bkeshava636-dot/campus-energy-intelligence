"""
Live E2E Verification Script against running FastAPI server (http://127.0.0.1:8000).
Exercises Scenarios A, B, C, D and records exact API responses.
"""

from __future__ import annotations

import json
from datetime import date
from pathlib import Path

import httpx

BASE = "http://127.0.0.1:8000"


def main() -> None:
    evidence = {}
    with httpx.Client(base_url=BASE, timeout=30.0) as client:
        # Health & Reset simulator
        h = client.get("/health").json()
        evidence["health"] = h

        # Scenario A: Normal campus operation
        client.delete("/api/v1/twin/scenarios")
        twin_a = client.post("/api/v1/twin/control", json={"action": "step", "steps": 4}).json()
        sync_a = client.post("/api/v1/twin/sync").json()
        nilm_a = client.post("/api/v1/buildings/academic_block/nilm/run?model_name=fhmm&source_type=simulated").json()
        val_a = client.get("/api/v1/buildings/academic_block/validation?model_name=fhmm&source_type=simulated").json()
        ov_a = client.get("/api/v1/buildings/academic_block/overview?source_type=simulated").json()
        evidence["scenario_a_normal"] = {
            "total_campus_power_kw": twin_a["total_campus_power_kw"],
            "buildings_count": len(twin_a["buildings"]),
            "sync": sync_a,
            "nilm_run": nilm_a,
            "overview_latest_kw": ov_a["latest_power_kw"],
            "validation_has_data": val_a["has_validation"],
            "validation_mae_w": val_a["metrics"]["overall_mae_w"] if val_a.get("metrics") else None,
            "validation_residual_fraction": val_a["metrics"]["residual_fraction"] if val_a.get("metrics") else None,
        }

        # Scenario B: After-hours AC operation
        twin_b = client.post(
            "/api/v1/twin/scenarios",
            json={
                "scenario_type": "ac_after_hours",
                "building_id": "academic_block",
                "affected_appliance_id": "ab_ac_1",
                "duration_minutes": 120,
                "intensity": 1.4,
            },
        ).json()
        client.post("/api/v1/twin/sync")
        client.post("/api/v1/buildings/academic_block/nilm/run?model_name=fhmm&source_type=simulated")
        scan_b = client.post("/api/v1/buildings/academic_block/alerts/scan?model_name=fhmm&source_type=simulated").json()
        alerts_b = client.get("/api/v1/alerts?building_code=academic_block").json()
        ab_b = next(b for b in twin_b["buildings"] if b["id"] == "academic_block")
        evidence["scenario_b_after_hours_ac"] = {
            "twin_alerts_count": len(twin_b["alerts"]),
            "twin_building_agg_kw": ab_b["aggregate_power_kw"],
            "twin_nilm_estimates_kw": ab_b["nilm_estimates_kw"],
            "backend_alerts_scanned": scan_b,
            "latest_backend_alert": alerts_b[0] if alerts_b else None,
        }

        # Scenario C: Extended pump operation (Hostel)
        twin_c = client.post(
            "/api/v1/twin/scenarios",
            json={
                "scenario_type": "pump_abnormal",
                "building_id": "hostel",
                "affected_appliance_id": "hs_pump_1",
                "duration_minutes": 180,
                "intensity": 1.2,
                "include_pump_telemetry": True,
            },
        ).json()
        client.post("/api/v1/twin/sync")
        client.post("/api/v1/buildings/hostel/nilm/run?model_name=fhmm&source_type=simulated")
        scan_c = client.post("/api/v1/buildings/hostel/alerts/scan?model_name=fhmm&source_type=simulated").json()
        hs_c = next(b for b in twin_c["buildings"] if b["id"] == "hostel")
        evidence["scenario_c_extended_pump"] = {
            "twin_alerts_for_hostel": [a for a in twin_c["alerts"] if a["building_id"] == "hostel"],
            "hostel_agg_kw": hs_c["aggregate_power_kw"],
            "hostel_nilm_kw": hs_c["nilm_estimates_kw"],
            "backend_alerts_scanned": scan_c,
        }

        # Scenario D: Solar and flexible-load scheduling
        opt_d = client.post(
            "/api/v1/optimisation/run",
            json={
                "building_code": "hostel",
                "target_date": date.today().isoformat(),
                "appliance_name": "Water Pump A",
                "required_hours": 2,
                "allowed_start_hour": 6,
                "allowed_end_hour": 22,
            },
        ).json()
        evidence["scenario_d_solar_optimisation"] = {
            "recommendation": opt_d["recommendation"],
            "base_load_source": opt_d["base_load_source"],
            "advisory_only": True,
        }

    out_path = Path(__file__).resolve().parents[1] / "experiments" / "results" / "live_e2e_evidence.json"
    out_path.write_text(json.dumps(evidence, indent=2), encoding="utf-8")
    print(json.dumps(evidence, indent=2))


if __name__ == "__main__":
    main()
