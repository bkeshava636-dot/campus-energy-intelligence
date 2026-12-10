"""Tests for verified Seq2Point checkpoint loading, live inference, and safeguards."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

from fastapi.testclient import TestClient
import numpy as np
import pytest

from app.db import Base, SessionLocal, engine
from app.main import app
from app.seed import seed_defaults
from ml.nilm.inference_service import (
    COMBED_SEQ2POINT_CKPT,
    get_nilm_deployment_status,
    get_preferred_model_name,
    infer_from_aggregate_records,
    load_combed_seq2point_model,
)
from ml.nilm.models import Seq2PointNilmModel


def test_untrained_seq2point_refuses_inference():
    untrained = Seq2PointNilmModel()
    assert untrained.is_trained is False
    with pytest.raises(RuntimeError, match="not trained"):
        untrained.predict(np.array([1500.0, 2000.0, 2500.0]))


def test_combed_checkpoint_loading_deterministic_and_masked():
    assert COMBED_SEQ2POINT_CKPT.exists()
    model = load_combed_seq2point_model()
    assert model.is_trained is True
    assert model.training_dataset == "COMBED (IIIT Delhi - Academic Block)"
    assert model.active_categories == ["ac", "lighting", "lab_equipment"]
    assert "water_pump" not in model.active_categories

    t0 = datetime(2026, 12, 10, 10, 0, tzinfo=timezone.utc)
    records = [
        {"ts": (t0 + timedelta(seconds=30 * i)).isoformat(), "total_power_w": 6500.0 + 400.0 * np.sin(i / 3.0)}
        for i in range(25)
    ]

    pred1, meta1 = infer_from_aggregate_records(records, model_name="seq2point", source_type="combed")
    pred2, _ = infer_from_aggregate_records(records, model_name="seq2point", source_type="combed")

    # Deterministic predictions
    assert np.allclose(pred1[["ac", "lighting", "lab_equipment", "water_pump", "residual"]].to_numpy(),
                       pred2[["ac", "lighting", "lab_equipment", "water_pump", "residual"]].to_numpy())

    # Pump masking for COMBED
    assert np.allclose(pred1["water_pump"].to_numpy(), 0.0)

    # Residual accounting
    agg = np.array([r["total_power_w"] for r in records])
    known_sum = pred1["ac"].to_numpy() + pred1["lighting"].to_numpy() + pred1["lab_equipment"].to_numpy() + pred1["water_pump"].to_numpy()
    expected_res = np.clip(agg - known_sum, 0.0, None)
    assert np.allclose(pred1["residual"].to_numpy(), expected_res, atol=1e-4)

    assert meta1.checkpoint_status == "loaded_verified_checkpoint"
    assert meta1.model_name == "seq2point"
    assert meta1.training_dataset == "COMBED (IIIT Delhi - Academic Block)"


def test_preferred_model_selection_and_api_endpoints():
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    try:
        seed_defaults(db)
    finally:
        db.close()

    assert get_preferred_model_name("combed") == "seq2point"
    assert get_preferred_model_name("simulated") == "fhmm"

    status = get_nilm_deployment_status()
    assert status["preferred_models"]["combed"] == "seq2point"
    assert status["seq2point_checkpoint"]["exists"] is True
    assert status["seq2point_checkpoint"]["valid"] is True

    client = TestClient(app)
    s_res = client.get("/api/v1/nilm/status")
    assert s_res.status_code == 200
    assert s_res.json()["preferred_models"]["combed"] == "seq2point"

    twin_res = client.get("/api/v1/twin/hierarchy")
    assert twin_res.status_code == 200
    assert twin_res.json()["nilm_model_metadata"]["model_name"] == "fhmm"

    # Run COMBED inference without specifying model_name -> auto-selects seq2point
    t0 = datetime(2026, 12, 10, 12, 0, tzinfo=timezone.utc)
    ingest_payload = {
        "source_type": "combed",
        "readings": [
            {"building_code": "academic_block", "ts": (t0 + timedelta(seconds=30 * i)).isoformat(), "total_power_w": 7200.0 + i * 25.0}
            for i in range(20)
        ],
    }
    ing = client.post("/api/v1/ingest/aggregate", json=ingest_payload)
    assert ing.status_code == 200

    run_res = client.post("/api/v1/buildings/academic_block/nilm/run?source_type=combed")
    assert run_res.status_code == 200
    body = run_res.json()
    assert body["model_name"] == "seq2point"
    assert body["checkpoint_status"] == "loaded_verified_checkpoint"
    assert body["training_dataset"] == "COMBED (IIIT Delhi - Academic Block)"

    preds = client.get("/api/v1/buildings/academic_block/nilm?source_type=combed&limit=20")
    assert preds.status_code == 200
    rows = preds.json()
    assert len(rows) > 0
    assert all(r["model_name"] == "seq2point" for r in rows)
    assert all(r["pump_w"] == 0.0 for r in rows)
