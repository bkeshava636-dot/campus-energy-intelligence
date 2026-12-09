"""
COMBED (Commercial Building Energy Dataset) Adapter.
Strictly inspects channel names and maps ONLY genuinely matching channels
to target categories. Unmapped categories are left as None rather than fabricated.
"""

from __future__ import annotations

from pathlib import Path
from typing import Dict, Optional

import pandas as pd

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
    df[ts_col] = pd.to_datetime(df[ts_col], utc=True)
    return df.sort_values(ts_col).reset_index(drop=True)
