"""
COMBED (Commercial Building Energy Dataset) Adapter.
Strictly inspects channel names and maps ONLY genuinely matching channels
to target categories. Unmapped categories are left as None rather than fabricated.
"""

from __future__ import annotations

from pathlib import Path
from typing import Dict, Optional, Tuple

import pandas as pd

from ml.nilm.preprocessing import validate_power_dataframe

COMBED_CHANNEL_MAP: Dict[str, str] = {
    "ahu": "ac",
    "chiller": "ac",
    "hvac": "ac",
    "ac": "ac",
    "light": "lighting",
    "lighting": "lighting",
    "ups": "lab_equipment",
    "lab": "lab_equipment",
    "plug": "lab_equipment",
    "pump": "water_pump",
}


def map_combed_channel(channel_name: str) -> Optional[str]:
    lower = channel_name.lower()
    for keyword, target_cat in COMBED_CHANNEL_MAP.items():
        if keyword in lower:
            return target_cat
    return None


def load_combed_csv(csv_path: str | Path, ts_col: str = "timestamp", power_col: str = "power_w") -> pd.DataFrame:
    df = pd.read_csv(csv_path)
    df = df.rename(columns={ts_col: "ts", power_col: "power_w"})
    cleaned, _ = validate_power_dataframe(df, ts_col="ts", power_cols=["power_w"])
    return cleaned


def load_combed_directory(
    dir_path: str | Path,
    aggregate_filename_hint: str = "main",
    ts_col: str = "timestamp",
    power_col: str = "power_w",
) -> Tuple[pd.DataFrame, pd.DataFrame, Dict[str, object]]:
    """
    Loads a COMBED export directory of channel CSVs.
    Returns (agg_df, gt_df, mapping_report) without inventing unmapped categories.
    """
    root = Path(dir_path)
    if not root.exists():
        raise FileNotFoundError(f"COMBED directory not found: {root}")

    agg_df: Optional[pd.DataFrame] = None
    gt_frames: Dict[str, pd.Series] = {}
    unmapped_files: list[str] = []
    mapped_files: Dict[str, str] = {}

    for csv_file in sorted(root.glob("*.csv")):
        stem = csv_file.stem.lower()
        df = load_combed_csv(csv_file, ts_col=ts_col, power_col=power_col).set_index("ts")
        if aggregate_filename_hint in stem or "total" in stem or "aggregate" in stem:
            agg_df = df.rename(columns={"power_w": "total_power_w"})
            continue

        cat = map_combed_channel(stem)
        if cat is None:
            unmapped_files.append(csv_file.name)
            continue

        mapped_files[csv_file.name] = cat
        if cat in gt_frames:
            gt_frames[cat] = gt_frames[cat].add(df["power_w"], fill_value=0.0)
        else:
            gt_frames[cat] = df["power_w"]

    if agg_df is None:
        raise ValueError(f"No aggregate/main meter CSV found in {root}")

    gt_df = pd.DataFrame(gt_frames).fillna(0.0).reset_index()
    report = {
        "mapped_channels": mapped_files,
        "unmapped_channels": unmapped_files,
        "available_target_categories": sorted(gt_frames.keys()),
    }
    return agg_df.reset_index(), gt_df, report


def load_iiitd_combed_building(
    building_dir: str | Path,
    resample_freq: str = "30s",
) -> Tuple[pd.DataFrame, pd.DataFrame, Dict[str, object]]:
    """
    Loads an extracted IIITD COMBED building folder (e.g. data/raw/combed/iiitd/Academic Block).
    Reads headerless epoch-ms Power.csv files, maps ONLY genuine matching channels
    ('AHU' -> 'ac', 'Light' -> 'lighting', 'Power Sockets'/'UPS Sockets' -> 'lab_equipment'),
    and resamples to a uniform interval without fabricating missing categories.
    """
    root = Path(building_dir)
    if not root.exists():
        raise FileNotFoundError(f"COMBED building dir not found: {root}")

    def _read_power_csv(path: Path) -> pd.Series:
        raw = pd.read_csv(path, header=None, names=["epoch_ms", "power_w"])
        raw["ts"] = pd.to_datetime(raw["epoch_ms"], unit="ms", utc=True)
        raw["power_w"] = pd.to_numeric(raw["power_w"], errors="coerce").clip(lower=0.0)
        s = raw.dropna(subset=["ts"]).drop_duplicates(subset=["ts"]).set_index("ts")["power_w"].sort_index()
        return s.resample(resample_freq).mean().ffill(limit=2)

    mains_path = root / "Building Total Mains" / "0" / "Power.csv"
    if not mains_path.exists():
        raise FileNotFoundError(f"Missing Building Total Mains Power.csv in {root}")

    agg_series = _read_power_csv(mains_path).dropna()

    # Map genuine submeter channels
    cat_series: Dict[str, pd.Series] = {}
    mapped_channels: Dict[str, str] = {}
    unmapped_channels: list[str] = []

    for power_file in sorted(root.rglob("Power.csv")):
        rel = power_file.relative_to(root)
        top_folder = rel.parts[0]
        if top_folder in ("Building Total Mains", "Floor Total"):
            continue
        cat = map_combed_channel(top_folder)
        if cat is None:
            unmapped_channels.append(str(rel))
            continue
        mapped_channels[str(rel)] = cat
        s = _read_power_csv(power_file)
        if cat in cat_series:
            cat_series[cat] = cat_series[cat].add(s, fill_value=0.0)
        else:
            cat_series[cat] = s

    gt_df = pd.DataFrame(cat_series).reindex(agg_series.index).fillna(0.0)
    agg_df = pd.DataFrame({"ts": agg_series.index, "total_power_w": agg_series.values})
    gt_out = gt_df.reset_index().rename(columns={"index": "ts"})

    report = {
        "building_dir": str(root.name),
        "resample_freq": resample_freq,
        "mapped_channels": mapped_channels,
        "unmapped_channels": unmapped_channels,
        "available_target_categories": sorted(cat_series.keys()),
        "missing_target_categories": [c for c in ("ac", "lighting", "lab_equipment", "water_pump") if c not in cat_series],
        "start_ts": str(agg_series.index.min()),
        "end_ts": str(agg_series.index.max()),
        "num_samples": int(len(agg_series)),
    }
    return agg_df, gt_out, report
