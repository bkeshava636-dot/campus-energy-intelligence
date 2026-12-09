from datetime import date, datetime, time
from typing import Literal, Optional

from pydantic import BaseModel, Field, model_validator

SourceType = Literal["simulated", "combed", "real_hybrid"]
ApplianceCategory = Literal["ac", "lighting", "lab_equipment", "water_pump", "residual"]
AlertAction = Literal["confirmed", "rejected"]


class BuildingOut(BaseModel):
    id: int
    code: str
    name: str
    open_time: time
    close_time: time
    max_capacity_kw: float

    model_config = {"from_attributes": True}


class AggregateReadingIn(BaseModel):
    building_code: str
    ts: datetime
    total_power_w: float = Field(ge=0.0)
    energy_kwh: Optional[float] = Field(default=None, ge=0.0)


class AggregateBatchIn(BaseModel):
    source_type: SourceType = "simulated"
    readings: list[AggregateReadingIn]


class GroundTruthReadingIn(BaseModel):
    building_code: str
    ts: datetime
    category: ApplianceCategory
    actual_power_w: float = Field(ge=0.0)


class GroundTruthBatchIn(BaseModel):
    source_type: SourceType = "simulated"
    readings: list[GroundTruthReadingIn]


class TelemetryContextIn(BaseModel):
    building_code: str
    ts: datetime
    occupancy_count: Optional[int] = None
    pir_active: Optional[bool] = None
    water_flow_lpm: Optional[float] = None
    water_level_pct: Optional[float] = None
    ambient_temp_c: Optional[float] = None


class TelemetryContextBatchIn(BaseModel):
    source_type: SourceType = "simulated"
    readings: list[TelemetryContextIn]


class NilmPredictionOut(BaseModel):
    ts: datetime
    model_name: str
    ac_w: float
    lighting_w: float
    lab_w: float
    pump_w: float
    residual_w: float
    source_type: str

    model_config = {"from_attributes": True}


class AlertActionIn(BaseModel):
    status: AlertAction
    reviewed_by: str = "admin"


class WasteAlertOut(BaseModel):
    id: int
    building_id: int
    detected_at: datetime
    time_range_start: Optional[datetime] = None
    time_range_end: Optional[datetime] = None
    alert_type: str = "general_anomaly"
    severity: str = "medium"
    confidence: str = "medium"
    category: str
    issue_title: str
    estimated_power_kw: float
    estimated_extra_kwh: Optional[float]
    evidence: dict
    has_occupancy_telemetry: bool
    has_water_telemetry: bool
    suggested_action: str
    status: str
    reviewed_by: Optional[str]
    reviewed_at: Optional[datetime]

    model_config = {"from_attributes": True}


class OptimiseRequestIn(BaseModel):
    building_code: str
    target_date: date
    appliance_name: str = "Water Pump A"
    required_hours: int = Field(default=2, ge=1, le=12)
    allowed_start_hour: int = Field(default=6, ge=0, le=23)
    allowed_end_hour: int = Field(default=22, ge=1, le=24)
    peak_dc_kw: float = Field(default=15.0, ge=1.0, le=500.0)
    require_contiguous: bool = True
    tariff_override_inr: Optional[list[float]] = None
    solar_override_kw: Optional[list[float]] = None

    @model_validator(mode="after")
    def validate_schedule_window(self) -> "OptimiseRequestIn":
        if self.allowed_end_hour <= self.allowed_start_hour:
            raise ValueError("allowed_end_hour must be greater than allowed_start_hour")
        if self.required_hours > (self.allowed_end_hour - self.allowed_start_hour):
            raise ValueError("required_hours exceeds permitted operating window length")
        if self.tariff_override_inr is not None and len(self.tariff_override_inr) != 24:
            raise ValueError("tariff_override_inr must contain exactly 24 hourly values")
        if self.solar_override_kw is not None and len(self.solar_override_kw) != 24:
            raise ValueError("solar_override_kw must contain exactly 24 hourly values")
        return self
