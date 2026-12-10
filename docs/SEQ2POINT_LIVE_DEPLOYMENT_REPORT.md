# Seq2Point Live Deployment Report

**Date:** 2026-12-10  
**Project:** URJASETU – Campus Energy Intelligence  

---

## 1. Root Cause Findings

1. **Missing Trained Checkpoint on Disk**: `backend/scripts/run_experiments.py` trained `Seq2PointNilmModel(epochs=35, batch_size=256)` on the IIITD COMBED Academic Block dataset (`58,133` training samples) and reported `683.24 W` overall MAE on held-out test data (`24,915` samples), but did not persist the trained PyTorch `state_dict` or normalization scale (`scale_w`) to disk.
2. **Untrained Weights Risk**: `Seq2PointNilmModel` had no `is_trained` guard, so instantiating `Seq2PointNilmModel()` via `inference_service.py` would have executed inference with randomly initialized weights.
3. **FHMM Hardcoded Defaults**: `inference_service.py`, `analytics.py`, `api.ts`, and `App.tsx` defaulted to `fhmm`, and `App.tsx` displayed a static `Model: FHMM` badge.

---

## 2. Changes Applied

1. **Checkpoint Persistence & Safety Guard (`backend/ml/nilm/models.py`)**:
   - Added `is_trained`, `training_dataset`, `checkpoint_path`, and `model_version` (`seq2point-combed-v1`) to `Seq2PointNilmModel`.
   - Added `RuntimeError` guard in `Seq2PointNilmModel.predict()` refusing inference if `not self.is_trained`.
   - Implemented `save_checkpoint()` and `load_checkpoint()` persisting `state_dict`, `window_size=19`, `scale_w`, `active_categories`, `seed=42`, `training_dataset`, and provenance metadata.
2. **Reproducible COMBED Checkpoint Training (`backend/scripts/train_seq2point_combed.py`)**:
   - Trained `Seq2PointNilmModel(window_size=19, epochs=35, batch_size=256, seed=42)` on the chronological 70% COMBED Academic Block split (`58,133` samples).
   - Verified held-out evaluation on `24,915` samples: **Overall MAE = 683.24 W** (matching the documented offline benchmark).
   - Exported `backend/ml/checkpoints/seq2point_combed_academic_block.pt` and `backend/ml/checkpoints/seq2point_combed_academic_block_meta.json`.
3. **Verified Checkpoint Loading & Preferred Model Routing (`backend/ml/nilm/inference_service.py`, `backend/app/routers/analytics.py`)**:
   - Added thread-safe `load_combed_seq2point_model()` and `get_preferred_model_name(source_type)` returning `"seq2point"` when `source_type == "combed"` and the verified `.pt` checkpoint exists, and `"fhmm"` otherwise.
   - Preserved `fhmm` and `threshold` as selectable alternatives.
   - Added `GET /api/v1/nilm/status` exposing preferred models, checkpoint validity, version, training dataset, and masked categories (`["water_pump"]`).
   - Preserved aggregate-only inference (zero ground-truth access) and explicit `residual` energy calculation.
4. **3D Twin Bridge & Frontend Consistency (`backend/app/twin_bridge.py`, `backend/app/routers/twin.py`, `frontend/src/services/api.ts`, `frontend/src/App.tsx`)**:
   - Added `estimate_categories_with_meta` and `GET /api/v1/twin/hierarchy?model_name=...` exposing `nilm_model_metadata`.
   - Upgraded **Appliance Monitoring** with a model selector (`Auto (Preferred)`, `Seq2Point (COMBED Trained)`, `FHMM`, `Threshold`), **Run NILM** trigger, and live provenance bar (`Model`, `Version`, `Training Dataset`, `Checkpoint Status`, and COMBED water-pump masking notice).

---

## 3. Checkpoint Provenance

- **Checkpoint File**: `backend/ml/checkpoints/seq2point_combed_academic_block.pt`
- **Training Dataset**: `COMBED (IIIT Delhi - Academic Block)` (`30s` sampling)
- **Train / Held-Out Test Split**: `58,133` / `24,915` samples (chronological 70/30)
- **Input Window**: `19` samples (`window_size = 19`)
- **Active Categories**: `["ac", "lighting", "lab_equipment"]`
- **Masked Categories**: `["water_pump"]` (`0.0 W` output)
- **Held-Out Overall MAE**: `683.24 W`

---

## 4. Verification Results

- **Backend `pytest -q`**: `36 passed, 0 failed in 21.84s` (including [test_seq2point_live.py](file:///d:/Development/Projects/campus-energy-intelligence/backend/tests/test_seq2point_live.py)).
- **Frontend Build**: `tsc --noEmit` and `vite build` exited with code `0` (`9.89s`).
- **Live Browser Verification (`http://localhost:5173`)**:
  - Verified `Source: COMBED` + `Academic Block` on **Appliance Monitoring** defaults to `Auto (Preferred: Seq2Point)` with `Model: SEQ2POINT`, `Version: seq2point-combed-v1`, `Training Dataset: COMBED (IIIT Delhi - Academic Block)`, `Checkpoint: Verified (.pt loaded)`, water-pump masking note, and `Run NILM` stacked area chart.
  - Verified **3D Digital Twin** rendered cleanly with `0` console errors and `0` HTTP `4xx`/`5xx` errors.
  - Host-verified screenshot: `C:/Users/bhrao/.gemini/antigravity/brain/2caaa3e9-2438-4585-b89d-18c2696964ef/browser_evidence/1930f691-4f8a-4f33-a59f-52f6671de91b/final_step_14.png`.
