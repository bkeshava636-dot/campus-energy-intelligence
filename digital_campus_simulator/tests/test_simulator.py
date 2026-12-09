"""Comprehensive pytest suite verifying all Digital Campus Simulator requirements."""

from __future__ import annotations

from pathlib import Path
import numpy as np
import pandas as pd
import pytest

from simulator.config import create_default_campus_config
from simulator.engine import DigitalCampusSimulator, simulate_campus_window
from simulator.exporter import (
    AGGREGATE_FORBIDDEN_COLUMNS,
    export_simulation_datasets,
    validate_aggregate_separation,
)
from simulator.historical import generate_historical_datasets
from simulator.scenarios import ScenarioEvent


def _make_rng(seed: int = 42) -> np.random.Generator:
    return np.random.Generator(np.random.PCG64(seed))


def test_four_buildings_independent_and_single_meter():
    cfg = create_default_campus_config(sampling_interval_sec=10, random_seed=42)
    assert set(cfg.buildings.keys()) == {"academic_block", "computer_lab", "library", "hostel"}

    ts = pd.date_range("2026-01-05 10:00:00", periods=12, freq="10s")
    for bid in cfg.buildings:
        ds = simulate_campus_window(cfg, ts, [], _make_rng(), building_ids=[bid])
        assert set(ds.aggregate_meter["building_id"].unique()) == {bid}
        assert len(ds.aggregate_meter) == len(ts)


def test_different_buildings_exhibit_different_patterns():
    cfg = create_default_campus_config(sampling_interval_sec=30, random_seed=42)
    # 24 hours on a weekday
    ts = pd.date_range("2026-01-05 00:00:00", periods=2880, freq="30s")
    ds = simulate_campus_window(cfg, ts, [], _make_rng())
    means = ds.aggregate_meter.groupby("building_id")["aggregate_power_kw"].mean()
    # Hostel has high night/morning/evening, computer_lab has high daytime, etc.
    assert len(means.unique()) == 4
    # At 02:00 AM, hostel should be higher than computer_lab
    night_mask = ds.aggregate_meter["timestamp"].dt.hour == 2
    night_means = ds.aggregate_meter[night_mask].groupby("building_id")["aggregate_power_kw"].mean()
    assert night_means["hostel"] > night_means["computer_lab"]


def test_aggregate_equals_sum_of_appliances_plus_background():
    cfg = create_default_campus_config(sampling_interval_sec=10, random_seed=123)
    ts = pd.date_range("2026-01-05 11:00:00", periods=60, freq="10s")
    ds = simulate_campus_window(cfg, ts, [], _make_rng(123))

    app_sum = (
        ds.appliance_ground_truth.groupby(["timestamp", "building_id"])["actual_power_kw"]
        .sum()
        .reset_index()
        .rename(columns={"actual_power_kw": "app_sum_kw"})
    )
    merged = ds.aggregate_meter.merge(app_sum, on=["timestamp", "building_id"]).merge(
        ds.background_load[["timestamp", "building_id", "background_power_kw"]],
        on=["timestamp", "building_id"],
    )
    expected = merged["app_sum_kw"] + merged["background_power_kw"]
    assert np.allclose(merged["aggregate_power_kw"], expected, atol=1e-3)


def test_energy_calculation_accounts_for_sampling_interval():
    for interval in (1, 10, 30):
        cfg = create_default_campus_config(sampling_interval_sec=interval, random_seed=42)
        ts = pd.date_range("2026-01-05 10:00:00", periods=20, freq=f"{interval}s")
        ds = simulate_campus_window(cfg, ts, [], _make_rng(42))
        expected_energy = ds.aggregate_meter["aggregate_power_kw"] * (interval / 3600.0)
        assert np.allclose(ds.aggregate_meter["aggregate_energy_kwh"], expected_energy, atol=1e-5)


def test_appliance_schedules_and_limits():
    cfg = create_default_campus_config(sampling_interval_sec=30, random_seed=7)
    # 03:00 AM on Monday: academic AC should be OFF
    ts_night = pd.date_range("2026-01-05 03:00:00", periods=10, freq="30s")
    ds_night = simulate_campus_window(cfg, ts_night, [], _make_rng(7))
    acad_ac_night = ds_night.appliance_ground_truth[
        ds_night.appliance_ground_truth["appliance_id"] == "acad_ac_1"
    ]
    assert (acad_ac_night["on_off_state"] == False).all()
    assert (acad_ac_night["actual_power_kw"] == 0.0).all()

    # 11:00 AM on Monday: academic AC should be ON and within reasonable limits
    ts_day = pd.date_range("2026-01-05 11:00:00", periods=20, freq="30s")
    ds_day = simulate_campus_window(cfg, ts_day, [], _make_rng(7))
    acad_ac_day = ds_day.appliance_ground_truth[
        ds_day.appliance_ground_truth["appliance_id"] == "acad_ac_1"
    ]
    assert (acad_ac_day["on_off_state"] == True).all()
    assert (acad_ac_day["actual_power_kw"] > 0.0).all()
    assert (acad_ac_day["actual_power_kw"] <= 4.0).all()


def test_timestamps_aligned_across_all_datasets():
    cfg = create_default_campus_config(sampling_interval_sec=15, random_seed=42)
    ts = pd.date_range("2026-01-05 09:00:00", periods=24, freq="15s")
    ds = simulate_campus_window(cfg, ts, [], _make_rng())

    agg_ts = set(ds.aggregate_meter["timestamp"])
    gt_ts = set(ds.appliance_ground_truth["timestamp"])
    bg_ts = set(ds.background_load["timestamp"])
    sol_ts = set(ds.solar_generation["timestamp"])
    tar_ts = set(ds.electricity_tariff["timestamp"])
    assert agg_ts == gt_ts == bg_ts == sol_ts == tar_ts == set(ts)


def test_scenario_injection_modifies_ground_truth_and_aggregate():
    cfg = create_default_campus_config(sampling_interval_sec=30, random_seed=42)
    # 21:00 PM on Monday: Academic AC is normally OFF
    ts = pd.date_range("2026-01-05 21:00:00", periods=20, freq="30s")
    baseline = simulate_campus_window(cfg, ts, [], _make_rng(42), building_ids=["academic_block"])

    event_b = ScenarioEvent(
        scenario_id="sc_b_test",
        scenario_type="ac_after_hours",
        building_id="academic_block",
        affected_appliance_id="acad_ac_1",
        start_timestamp=pd.Timestamp("2026-01-05 21:00:00"),
        end_timestamp=pd.Timestamp("2026-01-05 21:10:00"),
    )
    injected = simulate_campus_window(cfg, ts, [event_b], _make_rng(42), building_ids=["academic_block"])

    ac_base = baseline.appliance_ground_truth[
        baseline.appliance_ground_truth["appliance_id"] == "acad_ac_1"
    ]["actual_power_kw"].sum()
    ac_inj = injected.appliance_ground_truth[
        injected.appliance_ground_truth["appliance_id"] == "acad_ac_1"
    ]["actual_power_kw"].sum()
    assert ac_base == 0.0
    assert ac_inj > 10.0

    # Reflected in aggregate meter
    assert injected.aggregate_meter["aggregate_power_kw"].mean() > baseline.aggregate_meter["aggregate_power_kw"].mean() + 1.5


def test_long_pump_scenario_and_optional_telemetry():
    cfg = create_default_campus_config(sampling_interval_sec=30, random_seed=42)
    # 14:00 PM on Monday: Hostel pump is normally OFF
    ts = pd.date_range("2026-01-05 14:00:00", periods=20, freq="30s")
    ev_c = ScenarioEvent(
        scenario_id="sc_c_test",
        scenario_type="long_pump_operation",
        building_id="hostel",
        affected_appliance_id="hostel_pump_1",
        start_timestamp=pd.Timestamp("2026-01-05 14:00:00"),
        end_timestamp=pd.Timestamp("2026-01-05 14:10:00"),
        include_pump_telemetry=True,
    )
    ds = simulate_campus_window(cfg, ts, [ev_c], _make_rng(42), building_ids=["hostel"])
    pump_gt = ds.appliance_ground_truth[ds.appliance_ground_truth["appliance_id"] == "hostel_pump_1"]
    assert (pump_gt["on_off_state"] == True).all()
    assert not ds.pump_telemetry.empty
    assert (ds.pump_telemetry["data_source"] == "synthetic_telemetry").all()


def test_solar_profile_and_capacity_limit():
    cfg = create_default_campus_config(sampling_interval_sec=30, random_seed=42)
    ts = pd.date_range("2026-01-05 00:00:00", periods=2880, freq="30s")
    ds = simulate_campus_window(cfg, ts, [], _make_rng(42))

    # Zero at night (00:00 - 05:00)
    night_sol = ds.solar_generation[ds.solar_generation["timestamp"].dt.hour < 5]
    assert (night_sol["solar_power_kw"] == 0.0).all()

    # Positive during noon (11:00 - 13:00)
    noon_sol = ds.solar_generation[ds.solar_generation["timestamp"].dt.hour == 12]
    assert (noon_sol["solar_power_kw"] > 0.0).all()

    # Never exceeds configured capacity
    assert (ds.solar_generation["solar_power_kw"] <= ds.solar_generation["solar_capacity_kw"]).all()


def test_tariff_assignment():
    cfg = create_default_campus_config(sampling_interval_sec=30, random_seed=42)
    ts = pd.DatetimeIndex(
        [
            "2026-01-05 08:00:00",
            "2026-01-05 11:00:00",
            "2026-01-05 14:00:00",
            "2026-01-05 19:00:00",
        ]
    )
    ds = simulate_campus_window(cfg, ts, [], _make_rng(42))
    rates = ds.electricity_tariff["tariff_inr_per_kwh"].tolist()
    assert rates == [8.0, 8.0, 8.0, 12.0]
    assert ds.electricity_tariff["is_illustrative"].all()


def test_reproducibility_with_random_seed():
    cfg1 = create_default_campus_config(sampling_interval_sec=10, random_seed=99)
    cfg2 = create_default_campus_config(sampling_interval_sec=10, random_seed=99)
    ts = pd.date_range("2026-01-05 09:00:00", periods=50, freq="10s")

    ds1 = simulate_campus_window(cfg1, ts, [], _make_rng(99))
    ds2 = simulate_campus_window(cfg2, ts, [], _make_rng(99))

    pd.testing.assert_frame_equal(ds1.aggregate_meter, ds2.aggregate_meter)
    pd.testing.assert_frame_equal(ds1.appliance_ground_truth, ds2.appliance_ground_truth)
    pd.testing.assert_frame_equal(ds1.solar_generation, ds2.solar_generation)


def test_ground_truth_separation_and_exports(tmp_path: Path):
    cfg = create_default_campus_config(sampling_interval_sec=10, random_seed=42)
    sim = DigitalCampusSimulator(cfg)
    sim.start()
    sim.advance_time(10)
    sim.pause()
    assert sim.status == "paused"
    sim.resume()
    assert sim.status == "running"

    paths = export_simulation_datasets(sim.history, cfg, tmp_path)
    agg_df = pd.read_csv(paths["aggregate_meter"])
    assert not AGGREGATE_FORBIDDEN_COLUMNS.intersection(set(agg_df.columns))
    assert (agg_df["data_source"] == "synthetic").all()

    gt_df = pd.read_csv(paths["appliance_ground_truth"])
    assert {"appliance_id", "appliance_category", "actual_power_kw", "actual_energy_kwh", "on_off_state"}.issubset(
        set(gt_df.columns)
    )

    # Verify leakage guard raises if someone tries to export leaked columns
    bad_df = agg_df.copy()
    bad_df["appliance_id"] = "leak"
    with pytest.raises(ValueError, match="Ground-truth leakage"):
        validate_aggregate_separation(bad_df)


@pytest.mark.parametrize("days", [30, 45, 60])
def test_historical_generation_30_45_60_days(tmp_path: Path, days: int):
    cfg = create_default_campus_config(sampling_interval_sec=30, random_seed=42)
    out_dir = tmp_path / f"hist_{days}"
    summary = generate_historical_datasets(
        config=cfg,
        start_date="2026-01-01 00:00:00",
        days=days,
        sampling_interval_sec=30,
        output_dir=out_dir,
        building_ids=["academic_block"],
        random_seed=42,
        chunk_timestamps=43200,
    )
    expected_timestamps = days * 86400 // 30
    assert summary.total_timestamps == expected_timestamps
    assert summary.row_counts["aggregate_meter"] == expected_timestamps
    assert Path(summary.file_paths["aggregate_meter"]).exists()
    assert Path(summary.file_paths["appliance_ground_truth"]).exists()
    assert Path(summary.file_paths["solar_generation"]).exists()
    assert Path(summary.file_paths["electricity_tariff"]).exists()
    assert Path(summary.file_paths["scenario_metadata"]).exists()
    assert Path(summary.file_paths["appliance_configuration"]).exists()
