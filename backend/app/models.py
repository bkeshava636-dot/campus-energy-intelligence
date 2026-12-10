from datetime import date, datetime, time
from typing import Optional

from sqlalchemy import (
    JSON,
    Boolean,
    Date,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    String,
    Text,
    Time,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db import Base


class Building(Base):
    __tablename__ = "buildings"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    code: Mapped[str] = mapped_column(String(64), unique=True, nullable=False)
    name: Mapped[str] = mapped_column(String(128), nullable=False)
    open_time: Mapped[time] = mapped_column(Time, default=time(9, 0), nullable=False)
    close_time: Mapped[time] = mapped_column(Time, default=time(18, 0), nullable=False)
    max_capacity_kw: Mapped[float] = mapped_column(Float, nullable=False)

    appliances: Mapped[list["Appliance"]] = relationship(back_populates="building", cascade="all, delete-orphan")


class Appliance(Base):
    __tablename__ = "appliances"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    building_id: Mapped[int] = mapped_column(ForeignKey("buildings.id", ondelete="CASCADE"), nullable=False)
    name: Mapped[str] = mapped_column(String(128), nullable=False)
    category: Mapped[str] = mapped_column(String(32), nullable=False)
    rated_power_w: Mapped[float] = mapped_column(Float, nullable=False)
    is_flexible: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    min_run_minutes: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    allowed_start_time: Mapped[Optional[time]] = mapped_column(Time, nullable=True)
    allowed_end_time: Mapped[Optional[time]] = mapped_column(Time, nullable=True)

    building: Mapped["Building"] = relationship(back_populates="appliances")


class AggregateMeterReading(Base):
    """Inference input ONLY. Never contains ground-truth submeter columns."""

    __tablename__ = "aggregate_meter_readings"
    __table_args__ = (UniqueConstraint("building_id", "ts", "source_type", name="uq_agg_building_ts_src"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    building_id: Mapped[int] = mapped_column(ForeignKey("buildings.id", ondelete="CASCADE"), nullable=False, index=True)
    ts: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, index=True)
    total_power_w: Mapped[float] = mapped_column(Float, nullable=False)
    energy_kwh: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    source_type: Mapped[str] = mapped_column(String(32), default="simulated", nullable=False)


class GroundTruthSubmeterReading(Base):
    """Isolated store for training and validation ONLY. Never read during inference."""

    __tablename__ = "ground_truth_submeter_readings"
    __table_args__ = (
        UniqueConstraint("building_id", "ts", "category", "source_type", name="uq_gt_building_ts_cat_src"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    building_id: Mapped[int] = mapped_column(ForeignKey("buildings.id", ondelete="CASCADE"), nullable=False, index=True)
    ts: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, index=True)
    category: Mapped[str] = mapped_column(String(32), nullable=False)
    actual_power_w: Mapped[float] = mapped_column(Float, nullable=False)
    source_type: Mapped[str] = mapped_column(String(32), default="simulated", nullable=False)


class TelemetryContext(Base):
    __tablename__ = "telemetry_context"
    __table_args__ = (UniqueConstraint("building_id", "ts", "source_type", name="uq_ctx_building_ts_src"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    building_id: Mapped[int] = mapped_column(ForeignKey("buildings.id", ondelete="CASCADE"), nullable=False, index=True)
    ts: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, index=True)
    occupancy_count: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    pir_active: Mapped[Optional[bool]] = mapped_column(Boolean, nullable=True)
    water_flow_lpm: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    water_level_pct: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    ambient_temp_c: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    source_type: Mapped[str] = mapped_column(String(32), default="simulated", nullable=False)


class TimetableAndHoliday(Base):
    __tablename__ = "timetables_and_holidays"
    __table_args__ = (UniqueConstraint("building_id", "target_date", name="uq_timetable_building_date"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    building_id: Mapped[int] = mapped_column(ForeignKey("buildings.id", ondelete="CASCADE"), nullable=False)
    target_date: Mapped[date] = mapped_column(Date, nullable=False)
    is_holiday: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    open_time: Mapped[time] = mapped_column(Time, nullable=False)
    close_time: Mapped[time] = mapped_column(Time, nullable=False)
    approved_evening_event: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)


class NilmPrediction(Base):
    __tablename__ = "nilm_predictions"
    __table_args__ = (
        UniqueConstraint("building_id", "ts", "model_name", "source_type", name="uq_nilm_building_ts_model_src"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    building_id: Mapped[int] = mapped_column(ForeignKey("buildings.id", ondelete="CASCADE"), nullable=False, index=True)
    ts: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, index=True)
    model_name: Mapped[str] = mapped_column(String(32), nullable=False)
    ac_w: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    lighting_w: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    lab_w: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    pump_w: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    residual_w: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    source_type: Mapped[str] = mapped_column(String(32), default="simulated", nullable=False)


class WasteAlert(Base):
    __tablename__ = "waste_alerts"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    building_id: Mapped[int] = mapped_column(ForeignKey("buildings.id", ondelete="CASCADE"), nullable=False)
    detected_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    time_range_start: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    time_range_end: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    alert_type: Mapped[str] = mapped_column(String(64), default="general_anomaly", nullable=False)
    severity: Mapped[str] = mapped_column(String(16), default="medium", nullable=False)
    confidence: Mapped[str] = mapped_column(String(16), default="medium", nullable=False)
    category: Mapped[str] = mapped_column(String(32), nullable=False)
    issue_title: Mapped[str] = mapped_column(String(256), nullable=False)
    estimated_power_kw: Mapped[float] = mapped_column(Float, nullable=False)
    estimated_extra_kwh: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    evidence: Mapped[dict] = mapped_column(JSON, nullable=False)
    has_occupancy_telemetry: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    has_water_telemetry: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    suggested_action: Mapped[str] = mapped_column(Text, nullable=False)
    status: Mapped[str] = mapped_column(String(32), default="pending_confirmation", nullable=False)
    reviewed_by: Mapped[Optional[str]] = mapped_column(String(128), nullable=True)
    reviewed_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)


class SolarTariffProfile(Base):
    __tablename__ = "solar_tariff_profiles"
    __table_args__ = (UniqueConstraint("target_date", "hour_of_day", name="uq_solar_date_hour"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    target_date: Mapped[date] = mapped_column(Date, nullable=False)
    hour_of_day: Mapped[int] = mapped_column(Integer, nullable=False)
    temp_c: Mapped[float] = mapped_column(Float, nullable=False)
    irradiance_wm2: Mapped[float] = mapped_column(Float, nullable=False)
    predicted_solar_kw: Mapped[float] = mapped_column(Float, nullable=False)
    tariff_inr_per_kwh: Mapped[float] = mapped_column(Float, nullable=False)


class DemandForecast(Base):
    __tablename__ = "demand_forecasts"
    __table_args__ = (
        UniqueConstraint("building_id", "target_date", "hour_of_day", "model_name", name="uq_fcst_building_date_hr_m"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    building_id: Mapped[int] = mapped_column(ForeignKey("buildings.id", ondelete="CASCADE"), nullable=False)
    target_date: Mapped[date] = mapped_column(Date, nullable=False)
    hour_of_day: Mapped[int] = mapped_column(Integer, nullable=False)
    model_name: Mapped[str] = mapped_column(String(32), nullable=False)
    predicted_kwh: Mapped[float] = mapped_column(Float, nullable=False)
    actual_kwh: Mapped[Optional[float]] = mapped_column(Float, nullable=True)


class ScheduleRecommendation(Base):
    __tablename__ = "schedule_recommendations"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    building_id: Mapped[int] = mapped_column(ForeignKey("buildings.id", ondelete="CASCADE"), nullable=False)
    appliance_id: Mapped[int] = mapped_column(ForeignKey("appliances.id", ondelete="CASCADE"), nullable=False)
    target_date: Mapped[date] = mapped_column(Date, nullable=False)
    recommended_start: Mapped[time] = mapped_column(Time, nullable=False)
    recommended_end: Mapped[time] = mapped_column(Time, nullable=False)
    expected_solar_kw: Mapped[float] = mapped_column(Float, nullable=False)
    baseline_cost_inr: Mapped[float] = mapped_column(Float, nullable=False)
    optimised_cost_inr: Mapped[float] = mapped_column(Float, nullable=False)
    expected_savings_inr: Mapped[float] = mapped_column(Float, nullable=False)
    rationale: Mapped[str] = mapped_column(Text, nullable=False)
    status: Mapped[str] = mapped_column(String(32), default="recommended", nullable=False)


class EvaluationRun(Base):
    __tablename__ = "evaluation_runs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    run_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    module: Mapped[str] = mapped_column(String(32), nullable=False)
    model_name: Mapped[str] = mapped_column(String(32), nullable=False)
    source_type: Mapped[str] = mapped_column(String(32), nullable=False)
    split_info: Mapped[str] = mapped_column(Text, nullable=False)
    metrics: Mapped[dict] = mapped_column(JSON, nullable=False)


class Classroom(Base):
    __tablename__ = "classrooms"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    code: Mapped[str] = mapped_column(String(64), unique=True, nullable=False)
    name: Mapped[str] = mapped_column(String(128), nullable=False)
    class_name: Mapped[str] = mapped_column(String(64), nullable=False)
    building_code: Mapped[str] = mapped_column(String(64), default="academic_block", nullable=False)
    twin_room_id: Mapped[str] = mapped_column(String(64), nullable=False)
    open_time: Mapped[time] = mapped_column(Time, default=time(9, 0), nullable=False)
    close_time: Mapped[time] = mapped_column(Time, default=time(17, 0), nullable=False)

    timetable_entries: Mapped[list["TimetableEntry"]] = relationship(
        back_populates="classroom", cascade="all, delete-orphan"
    )
    approved_events: Mapped[list["ApprovedClassroomEvent"]] = relationship(
        back_populates="classroom", cascade="all, delete-orphan"
    )


class TimetableEntry(Base):
    __tablename__ = "timetable_entries"
    __table_args__ = (
        UniqueConstraint("classroom_id", "start_time", "end_time", name="uq_tt_classroom_slot"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    classroom_id: Mapped[int] = mapped_column(ForeignKey("classrooms.id", ondelete="CASCADE"), nullable=False, index=True)
    period_label: Mapped[str] = mapped_column(String(64), nullable=False)
    start_time: Mapped[time] = mapped_column(Time, nullable=False)
    end_time: Mapped[time] = mapped_column(Time, nullable=False)
    activity_type: Mapped[str] = mapped_column(String(32), nullable=False)
    is_break: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    approved_event: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    classroom: Mapped["Classroom"] = relationship(back_populates="timetable_entries")


class ApprovedClassroomEvent(Base):
    __tablename__ = "approved_classroom_events"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    classroom_id: Mapped[int] = mapped_column(ForeignKey("classrooms.id", ondelete="CASCADE"), nullable=False, index=True)
    event_date: Mapped[date] = mapped_column(Date, nullable=False)
    start_time: Mapped[time] = mapped_column(Time, nullable=False)
    end_time: Mapped[time] = mapped_column(Time, nullable=False)
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    approved_by: Mapped[str] = mapped_column(String(128), default="campus_admin", nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)

    classroom: Mapped["Classroom"] = relationship(back_populates="approved_events")


class TimetableRuleConfig(Base):
    __tablename__ = "timetable_rule_configs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    category: Mapped[str] = mapped_column(String(32), unique=True, nullable=False)
    grace_minutes: Mapped[int] = mapped_column(Integer, nullable=False)


class TimetableWasteAlert(Base):
    __tablename__ = "timetable_waste_alerts"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    classroom_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("classrooms.id", ondelete="SET NULL"), nullable=True, index=True
    )
    classroom_name: Mapped[str] = mapped_column(String(128), nullable=False)
    class_name: Mapped[str] = mapped_column(String(64), nullable=False)
    scheduled_activity: Mapped[str] = mapped_column(String(64), nullable=False)
    appliance_id: Mapped[str] = mapped_column(String(64), nullable=False)
    appliance_name: Mapped[str] = mapped_column(String(128), nullable=False)
    category: Mapped[str] = mapped_column(String(32), nullable=False)
    expected_state: Mapped[str] = mapped_column(String(16), nullable=False)
    actual_state: Mapped[str] = mapped_column(String(16), nullable=False)
    power_kw: Mapped[float] = mapped_column(Float, nullable=False)
    start_time: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    last_seen_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    duration_minutes: Mapped[float] = mapped_column(Float, nullable=False)
    estimated_extra_kwh: Mapped[float] = mapped_column(Float, nullable=False)
    severity: Mapped[str] = mapped_column(String(16), default="medium", nullable=False)
    evidence: Mapped[dict] = mapped_column(JSON, nullable=False)
    suggested_action: Mapped[str] = mapped_column(Text, nullable=False)
    status: Mapped[str] = mapped_column(String(32), default="pending_confirmation", nullable=False)
    is_demo: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    reviewed_by: Mapped[Optional[str]] = mapped_column(String(128), nullable=True)
    reviewed_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
