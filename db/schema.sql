-- Campus Energy Intelligence — PostgreSQL / Supabase Schema

CREATE TYPE appliance_category AS ENUM (
    'ac', 'lighting', 'lab_equipment', 'water_pump', 'residual'
);

CREATE TYPE data_source_type AS ENUM (
    'simulated', 'combed', 'real_hybrid'
);

CREATE TYPE alert_status AS ENUM (
    'pending_confirmation', 'confirmed', 'rejected'
);

CREATE TABLE IF NOT EXISTS buildings (
    id              SERIAL PRIMARY KEY,
    code            TEXT UNIQUE NOT NULL,
    name            TEXT NOT NULL,
    open_time       TIME NOT NULL DEFAULT '09:00',
    close_time      TIME NOT NULL DEFAULT '18:00',
    max_capacity_kw DOUBLE PRECISION NOT NULL,
    created_at      TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS appliances (
    id                  SERIAL PRIMARY KEY,
    building_id         INT NOT NULL REFERENCES buildings(id) ON DELETE CASCADE,
    name                TEXT NOT NULL,
    category            appliance_category NOT NULL,
    rated_power_w       DOUBLE PRECISION NOT NULL,
    is_flexible         BOOLEAN NOT NULL DEFAULT FALSE,
    min_run_minutes     INT,
    allowed_start_time  TIME,
    allowed_end_time    TIME
);

-- Inference Input ONLY
CREATE TABLE IF NOT EXISTS aggregate_meter_readings (
    id              BIGSERIAL PRIMARY KEY,
    building_id     INT NOT NULL REFERENCES buildings(id) ON DELETE CASCADE,
    ts              TIMESTAMPTZ NOT NULL,
    total_power_w   DOUBLE PRECISION NOT NULL,
    energy_kwh      DOUBLE PRECISION,
    source_type     data_source_type NOT NULL DEFAULT 'simulated',
    UNIQUE (building_id, ts, source_type)
);
CREATE INDEX IF NOT EXISTS idx_agg_building_ts ON aggregate_meter_readings (building_id, ts DESC);

-- Training & Validation ONLY (strictly isolated from inference)
CREATE TABLE IF NOT EXISTS ground_truth_submeter_readings (
    id              BIGSERIAL PRIMARY KEY,
    building_id     INT NOT NULL REFERENCES buildings(id) ON DELETE CASCADE,
    ts              TIMESTAMPTZ NOT NULL,
    category        appliance_category NOT NULL,
    actual_power_w  DOUBLE PRECISION NOT NULL,
    source_type     data_source_type NOT NULL DEFAULT 'simulated',
    UNIQUE (building_id, ts, category, source_type)
);
CREATE INDEX IF NOT EXISTS idx_gt_building_ts ON ground_truth_submeter_readings (building_id, ts DESC);

CREATE TABLE IF NOT EXISTS telemetry_context (
    id              BIGSERIAL PRIMARY KEY,
    building_id     INT NOT NULL REFERENCES buildings(id) ON DELETE CASCADE,
    ts              TIMESTAMPTZ NOT NULL,
    occupancy_count INT,
    pir_active      BOOLEAN,
    water_flow_lpm  DOUBLE PRECISION,
    water_level_pct DOUBLE PRECISION,
    ambient_temp_c  DOUBLE PRECISION,
    source_type     data_source_type NOT NULL DEFAULT 'simulated',
    UNIQUE (building_id, ts, source_type)
);

CREATE TABLE IF NOT EXISTS timetables_and_holidays (
    id                      SERIAL PRIMARY KEY,
    building_id             INT NOT NULL REFERENCES buildings(id) ON DELETE CASCADE,
    target_date             DATE NOT NULL,
    is_holiday              BOOLEAN NOT NULL DEFAULT FALSE,
    open_time               TIME NOT NULL,
    close_time              TIME NOT NULL,
    approved_evening_event  BOOLEAN NOT NULL DEFAULT FALSE,
    notes                   TEXT,
    UNIQUE (building_id, target_date)
);

CREATE TABLE IF NOT EXISTS nilm_predictions (
    id              BIGSERIAL PRIMARY KEY,
    building_id     INT NOT NULL REFERENCES buildings(id) ON DELETE CASCADE,
    ts              TIMESTAMPTZ NOT NULL,
    model_name      TEXT NOT NULL,
    ac_w            DOUBLE PRECISION NOT NULL DEFAULT 0,
    lighting_w      DOUBLE PRECISION NOT NULL DEFAULT 0,
    lab_w           DOUBLE PRECISION NOT NULL DEFAULT 0,
    pump_w          DOUBLE PRECISION NOT NULL DEFAULT 0,
    residual_w      DOUBLE PRECISION NOT NULL DEFAULT 0,
    source_type     data_source_type NOT NULL DEFAULT 'simulated',
    UNIQUE (building_id, ts, model_name, source_type)
);

CREATE TABLE IF NOT EXISTS waste_alerts (
    id                          SERIAL PRIMARY KEY,
    building_id                 INT NOT NULL REFERENCES buildings(id) ON DELETE CASCADE,
    detected_at                 TIMESTAMPTZ NOT NULL,
    time_range_start            TIMESTAMPTZ,
    time_range_end              TIMESTAMPTZ,
    alert_type                  TEXT NOT NULL DEFAULT 'general_anomaly',
    severity                    TEXT NOT NULL DEFAULT 'medium',
    confidence                  TEXT NOT NULL DEFAULT 'medium',
    category                    appliance_category NOT NULL,
    issue_title                 TEXT NOT NULL,
    estimated_power_kw          DOUBLE PRECISION NOT NULL,
    estimated_extra_kwh         DOUBLE PRECISION,
    evidence                    JSONB NOT NULL,
    has_occupancy_telemetry     BOOLEAN NOT NULL DEFAULT FALSE,
    has_water_telemetry         BOOLEAN NOT NULL DEFAULT FALSE,
    suggested_action            TEXT NOT NULL,
    status                      alert_status NOT NULL DEFAULT 'pending_confirmation',
    reviewed_by                 TEXT,
    reviewed_at                 TIMESTAMPTZ
);

CREATE TABLE IF NOT EXISTS solar_tariff_profiles (
    id                  SERIAL PRIMARY KEY,
    target_date         DATE NOT NULL,
    hour_of_day         INT NOT NULL CHECK (hour_of_day BETWEEN 0 AND 23),
    temp_c              DOUBLE PRECISION NOT NULL,
    irradiance_wm2      DOUBLE PRECISION NOT NULL,
    predicted_solar_kw  DOUBLE PRECISION NOT NULL,
    tariff_inr_per_kwh  DOUBLE PRECISION NOT NULL,
    UNIQUE (target_date, hour_of_day)
);

CREATE TABLE IF NOT EXISTS demand_forecasts (
    id              SERIAL PRIMARY KEY,
    building_id     INT NOT NULL REFERENCES buildings(id) ON DELETE CASCADE,
    target_date     DATE NOT NULL,
    hour_of_day     INT NOT NULL CHECK (hour_of_day BETWEEN 0 AND 23),
    model_name      TEXT NOT NULL,
    predicted_kwh   DOUBLE PRECISION NOT NULL,
    actual_kwh      DOUBLE PRECISION,
    created_at      TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    UNIQUE (building_id, target_date, hour_of_day, model_name)
);

CREATE TABLE IF NOT EXISTS schedule_recommendations (
    id                      SERIAL PRIMARY KEY,
    building_id             INT NOT NULL REFERENCES buildings(id) ON DELETE CASCADE,
    appliance_id            INT NOT NULL REFERENCES appliances(id) ON DELETE CASCADE,
    target_date             DATE NOT NULL,
    recommended_start       TIME NOT NULL,
    recommended_end         TIME NOT NULL,
    expected_solar_kw       DOUBLE PRECISION NOT NULL,
    baseline_cost_inr       DOUBLE PRECISION NOT NULL,
    optimised_cost_inr      DOUBLE PRECISION NOT NULL,
    expected_savings_inr    DOUBLE PRECISION NOT NULL,
    rationale               TEXT NOT NULL,
    status                  TEXT NOT NULL DEFAULT 'recommended'
);

CREATE TABLE IF NOT EXISTS evaluation_runs (
    id              SERIAL PRIMARY KEY,
    run_at          TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    module          TEXT NOT NULL,
    model_name      TEXT NOT NULL,
    source_type     data_source_type NOT NULL,
    split_info      TEXT NOT NULL,
    metrics         JSONB NOT NULL
);
