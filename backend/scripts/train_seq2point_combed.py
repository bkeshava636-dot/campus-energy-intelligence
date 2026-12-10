"""Reproducible training and checkpoint export for COMBED Academic Block Seq2Point NILM.

Usage (from backend/):
    python -m scripts.train_seq2point_combed
"""

from __future__ import annotations

from datetime import datetime, timezone
import json
from pathlib import Path

from ml.evaluation.metrics import evaluate_nilm
from ml.nilm.combed_adapter import load_iiitd_combed_building
from ml.nilm.models import Seq2PointNilmModel
from ml.nilm.preprocessing import chronological_split


def main() -> None:
    backend_dir = Path(__file__).resolve().parents[1]
    combed_dir = backend_dir / "data" / "raw" / "combed" / "iiitd" / "Academic Block"
    ckpt_dir = backend_dir / "ml" / "checkpoints"
    ckpt_dir.mkdir(parents=True, exist_ok=True)
    ckpt_path = ckpt_dir / "seq2point_combed_academic_block.pt"
    meta_path = ckpt_dir / "seq2point_combed_academic_block_meta.json"

    agg_df, gt_df, info = load_iiitd_combed_building(combed_dir, resample_freq="30s")
    agg_train, agg_test = chronological_split(agg_df, train_ratio=0.7)
    gt_train, gt_test = chronological_split(gt_df, train_ratio=0.7)

    model = Seq2PointNilmModel(window_size=19, epochs=35, batch_size=256, seed=42)
    model.training_dataset = "COMBED (IIIT Delhi - Academic Block)"
    model.model_version = "seq2point-combed-v1"
    model.fit(agg_train["total_power_w"].to_numpy(), gt_train)

    pred_test = model.predict(agg_test["total_power_w"].to_numpy())
    eval_metrics = evaluate_nilm(
        gt_test, pred_test, agg_test["total_power_w"].to_numpy(), on_threshold_w=200.0
    )

    provenance = {
        "model_name": model.name,
        "model_version": model.model_version,
        "training_dataset": model.training_dataset,
        "sampling_interval": "30s",
        "window_size": model.window_size,
        "scale_w": model.scale_w,
        "active_categories": model.active_categories,
        "masked_categories": info["missing_target_categories"],
        "train_range": {
            "start": str(agg_train["ts"].iloc[0]),
            "end": str(agg_train["ts"].iloc[-1]),
            "samples": len(agg_train),
        },
        "test_range": {
            "start": str(agg_test["ts"].iloc[0]),
            "end": str(agg_test["ts"].iloc[-1]),
            "samples": len(agg_test),
        },
        "offline_heldout_metrics": eval_metrics,
        "trained_at_utc": datetime.now(timezone.utc).isoformat(),
    }

    model.save_checkpoint(ckpt_path, metadata=provenance)
    meta_path.write_text(json.dumps(provenance, indent=2), encoding="utf-8")
    print(f"Saved Seq2Point checkpoint to {ckpt_path}")
    print(f"Held-out Overall MAE: {eval_metrics['overall_mae_w']} W")


if __name__ == "__main__":
    main()
