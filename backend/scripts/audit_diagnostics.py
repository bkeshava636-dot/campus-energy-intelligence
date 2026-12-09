from pathlib import Path
import numpy as np
import pandas as pd

from ml.nilm.combed_adapter import load_iiitd_combed_building
from ml.nilm.models import FhmmNilmModel, ThresholdNilmModel
from ml.nilm.preprocessing import chronological_split

combed_dir = Path("data/raw/combed/iiitd/Academic Block")
agg_df, gt_df, info = load_iiitd_combed_building(combed_dir, resample_freq="30s")

t_min, t_max = agg_df["ts"].min(), agg_df["ts"].max()
expected_slots = int((t_max - t_min).total_seconds() / 30) + 1
print(f"Date range: {t_min} -> {t_max}")
print(f"Expected 30s slots: {expected_slots}, Present: {len(agg_df)}, Missing: {expected_slots - len(agg_df)} ({(expected_slots - len(agg_df))/expected_slots*100:.2f}%)")
print(f"Aggregate W: mean={agg_df['total_power_w'].mean():.1f}, median={agg_df['total_power_w'].median():.1f}, max={agg_df['total_power_w'].max():.1f}")

for col in ["ac", "lighting", "lab_equipment"]:
    s = gt_df[col]
    print(f"GT {col}: mean={s.mean():.1f}W, min={s.min():.1f}W, max={s.max():.1f}W, pct>=200W={(s>=200).mean()*100:.2f}%, pct==0={(s==0).mean()*100:.2f}%")

gt_sum = gt_df[["ac", "lighting", "lab_equipment"]].sum(axis=1)
print(f"GT sum mean={gt_sum.mean():.1f}W vs Agg mean={agg_df['total_power_w'].mean():.1f}W (ratio={gt_sum.mean()/agg_df['total_power_w'].mean()*100:.2f}%)")

agg_train, agg_test = chronological_split(agg_df, 0.7)
gt_train, gt_test = chronological_split(gt_df, 0.7)

fhmm = FhmmNilmModel(n_states=3).fit(agg_train["total_power_w"].to_numpy(), gt_train)
print("FHMM learned states:", fhmm.states)
pred_fhmm = fhmm.predict(agg_test["total_power_w"].to_numpy())
for col in ["ac", "lighting", "lab_equipment", "water_pump", "residual"]:
    print(f"FHMM pred {col}: mean={pred_fhmm[col].mean():.1f}W (actual test mean={gt_test[col].mean() if col in gt_test.columns else 0.0:.1f}W)")
