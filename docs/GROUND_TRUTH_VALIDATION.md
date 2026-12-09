# Ground-Truth Validation Specification

## Module: `backend/ml/evaluation/validation_service.py`
- **Endpoint**: `GET /api/v1/buildings/{code}/validation?model_name=fhmm&source_type=simulated`
- **Isolation**: Joins `NilmPrediction`, `GroundTruthSubmeterReading`, and `AggregateMeterReading` strictly on aligned timestamps **after** inference has already completed.
- **Reported Metrics**:
  - Category-wise `mae_w`, `normalised_energy_error`, `event_precision`, `event_recall`, `event_f1`, and `active_threshold_w` (standby-aware).
  - Overall `overall_mae_w`, `fraction_energy_explained`, `residual_fraction`, and `false_positive_absent_w`.
- **Persistence**: Logs each evaluation run to `evaluation_runs` tagged by `source_type` (`simulated`, `combed`, `real_hybrid`).
