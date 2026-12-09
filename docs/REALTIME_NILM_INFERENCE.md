# Real-Time NILM Inference Specification

## Module: `backend/ml/nilm/inference_service.py`
- **Strict Ground-Truth Isolation**: `inference_service.py` has zero imports or queries against `GroundTruthSubmeterReading`.
- **Supported Models**: `threshold`, `fhmm`, `seq2point` (`MODEL_VERSION = "phase2-v2.0"`).
- **Timestamp Ordering & Deduplication**: Incoming records are converted to UTC, sorted chronologically, and deduplicated on `ts`.
- **Incomplete Window Handling**: When `input_samples < window_size` (e.g., `< 19` for `Seq2Point`), `_make_windows()` edge-pads the sequence and sets `incomplete_window_padded = true` in the response metadata.
- **Outputs**: Per-category estimates (`ac_w`, `lighting_w`, `lab_w`, `pump_w`), explicit `residual_w`, `model_version`, and `source_type`.
