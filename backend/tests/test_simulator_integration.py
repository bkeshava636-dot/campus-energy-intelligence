from datetime import datetime, timedelta, timezone
import inspect

from fastapi.testclient import TestClient

from app.main import app
import ml.nilm.inference_service as inf_svc
from ml.nilm.combed_adapter import map_combed_channel
from ml.nilm.inference_service import infer_from_aggregate_records


def test_inference_module_has_zero_ground_truth_dependency():
    src = inspect.getsource(inf_svc)
    assert "GroundTruthSubmeterReading" not in src
    assert "ground_truth" not in src.lower()


def test_short_incomplete_window_and_unordered_timestamps():
    # Only 5 samples (< Seq2Point window_size=19) and out-of-order timestamps
    t0 = datetime(2026, 12, 10, 10, 0, tzinfo=timezone(timedelta(hours=5, minutes=30)))
    records = [
        {"ts": (t0 + timedelta(seconds=30 * i)).isoformat(), "total_power_w": 2500.0 + i * 100}
        for i in [3, 0, 4, 1, 2]
    ]
    pred_df, meta = infer_from_aggregate_records(records, model_name="seq2point", source_type="simulated")
    assert meta.incomplete_window_padded is True
    assert meta.input_samples == 5
    assert meta.model_version == "phase2-v2.0"
    assert pred_df["ts"].is_monotonic_increasing
    assert (pred_df["residual"] >= 0.0).all()


def test_invalid_payloads_and_unknown_building():
    with TestClient(app) as client:
        # Unknown building -> 404
        r1 = client.post(
            "/api/v1/ingest/aggregate",
            json={
                "source_type": "simulated",
                "readings": [{"building_code": "unknown_bldg", "ts": "2026-12-10T10:00:00+05:30", "total_power_w": 1000.0}],
            },
        )
        assert r1.status_code == 404

        # Negative power -> 422
        r2 = client.post(
            "/api/v1/ingest/aggregate",
            json={
                "source_type": "simulated",
                "readings": [{"building_code": "library", "ts": "2026-12-10T10:00:00+05:30", "total_power_w": -50.0}],
            },
        )
        assert r2.status_code == 422

        # Invalid ground-truth category -> 422
        r3 = client.post(
            "/api/v1/ingest/ground-truth",
            json={
                "source_type": "simulated",
                "readings": [
                    {
                        "building_code": "library",
                        "ts": "2026-12-10T10:00:00+05:30",
                        "category": "elevator",
                        "actual_power_w": 500.0,
                    }
                ],
            },
        )
        assert r3.status_code == 422


def test_realtime_flow_without_ground_truth_then_isolated_validation():
    with TestClient(app) as client:
        t0 = datetime(2026, 12, 10, 11, 0, tzinfo=timezone(timedelta(hours=5, minutes=30)))
        agg = [
            {"building_code": "hostel", "ts": (t0 + timedelta(seconds=30 * i)).isoformat(), "total_power_w": 3200.0}
            for i in range(6)
        ]
        assert client.post("/api/v1/ingest/aggregate", json={"source_type": "simulated", "readings": agg}).status_code == 200

        # Run NILM inference with ZERO ground-truth rows for hostel
        run_res = client.post("/api/v1/buildings/hostel/nilm/run?model_name=fhmm&source_type=simulated")
        assert run_res.status_code == 200
        body = run_res.json()
        assert body["model_version"] == "phase2-v2.0"
        assert body["count"] >= 6

        # Validation on a source with zero ground-truth rows returns has_validation=False
        val_empty = client.get("/api/v1/buildings/hostel/validation?model_name=fhmm&source_type=real_hybrid").json()
        assert val_empty["has_validation"] is False

        # Now ingest isolated ground truth and verify evaluation works
        gt = []
        for i in range(6):
            ts = (t0 + timedelta(seconds=30 * i)).isoformat()
            gt.append({"building_code": "hostel", "ts": ts, "category": "ac", "actual_power_w": 1500.0})
            gt.append({"building_code": "hostel", "ts": ts, "category": "lighting", "actual_power_w": 800.0})
        assert client.post("/api/v1/ingest/ground-truth", json={"source_type": "simulated", "readings": gt}).status_code == 200

        val_after = client.get("/api/v1/buildings/hostel/validation?model_name=fhmm&source_type=simulated").json()
        assert val_after["has_validation"] is True
        assert "overall_mae_w" in val_after["metrics"]


def test_category_mapping_never_fabricates_pump():
    assert map_combed_channel("AHU_Main") == "ac"
    assert map_combed_channel("Light_Floor3") == "lighting"
    assert map_combed_channel("UPS_Sockets") == "lab_equipment"
    assert map_combed_channel("Lifts_0") is None
