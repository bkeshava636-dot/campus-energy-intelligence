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
