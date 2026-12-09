"""
NILM Disaggregation Models:
1. ThresholdNilmModel (Baseline)
2. FhmmNilmModel (Combinatorial / Factorial HMM-style state disaggregation)
3. Seq2PointNilmModel (PyTorch 1D-CNN sliding window)

All models take ONLY aggregate power readings at inference time and preserve
explicit `residual_w` when aggregate consumption is not fully explained.
"""

from __future__ import annotations

from itertools import product
from typing import Dict, List

import numpy as np
import pandas as pd
import torch
import torch.nn as nn
from sklearn.cluster import KMeans

TARGET_CATEGORIES = ["ac", "lighting", "lab_equipment", "water_pump"]


def compute_residual(aggregate_w: np.ndarray, preds: Dict[str, np.ndarray]) -> np.ndarray:
    explained = np.zeros_like(aggregate_w, dtype=float)
    for cat in TARGET_CATEGORIES:
        explained += np.clip(preds[cat], 0.0, None)
    return np.maximum(0.0, aggregate_w - explained)


class ThresholdNilmModel:
    """Simple edge/level threshold baseline using learned or nominal appliance levels."""

    name = "threshold"

    def __init__(self, nominal_watts: Dict[str, float] | None = None) -> None:
        self.nominal = nominal_watts or {
            "ac": 1500.0,
            "lighting": 800.0,
            "lab_equipment": 2000.0,
            "water_pump": 1000.0,
        }

    def fit(self, agg_w: np.ndarray, gt_df: pd.DataFrame) -> "ThresholdNilmModel":
        for cat in TARGET_CATEGORIES:
            if cat in gt_df.columns:
                active = gt_df[cat][gt_df[cat] > 50.0]
                if len(active) > 0:
                    self.nominal[cat] = float(np.median(active))
        return self

    def predict(self, agg_w: np.ndarray) -> pd.DataFrame:
        n = len(agg_w)
        out = {cat: np.zeros(n, dtype=float) for cat in TARGET_CATEGORIES}
        # Greedy step-wise residual matching (not fixed percentage)
        ordered = sorted(TARGET_CATEGORIES, key=lambda c: self.nominal[c], reverse=True)
        for i, total in enumerate(agg_w):
            rem = float(total)
            for cat in ordered:
                nom = self.nominal[cat]
                if rem >= 0.85 * nom:
                    out[cat][i] = nom
                    rem -= nom
        out["residual"] = compute_residual(agg_w, out)
        return pd.DataFrame(out)


class FhmmNilmModel:
    """
    Factorial HMM-style combinatorial state disaggregation.
    Learns discrete power states per appliance category from isolated training data,
    then infers the most likely joint state sequence from aggregate readings alone.
    """

    name = "fhmm"

    def __init__(self, n_states: int = 3) -> None:
        self.n_states = n_states
        self.states: Dict[str, List[float]] = {
            "ac": [0.0, 1500.0, 3000.0],
            "lighting": [0.0, 800.0],
            "lab_equipment": [0.0, 1500.0, 2000.0],
            "water_pump": [0.0, 1000.0],
        }

    def fit(self, agg_w: np.ndarray, gt_df: pd.DataFrame) -> "FhmmNilmModel":
        for cat in TARGET_CATEGORIES:
            if cat in gt_df.columns:
                vals = gt_df[cat].to_numpy(dtype=float).reshape(-1, 1)
                if len(np.unique(vals)) >= self.n_states:
                    km = KMeans(n_clusters=self.n_states, n_init="auto", random_state=42)
                    km.fit(vals)
                    centers = sorted([max(0.0, float(c[0])) for c in km.cluster_centers_])
                    centers[0] = 0.0 if centers[0] < 50.0 else centers[0]
                    self.states[cat] = centers
        return self

    def predict(self, agg_w: np.ndarray) -> pd.DataFrame:
        combos = list(product(*(self.states[c] for c in TARGET_CATEGORIES)))
        combo_matrix = np.array(combos, dtype=float)  # (K, 4)
        combo_sums = combo_matrix.sum(axis=1)  # (K,)

        # Temporal smoothing penalty to mimic HMM transition continuity
        n = len(agg_w)
        out = {cat: np.zeros(n, dtype=float) for cat in TARGET_CATEGORIES}
        prev_idx = 0
        for i, total in enumerate(agg_w):
            emission_err = np.abs(combo_sums - total)
            if i > 0:
                trans_penalty = 0.05 * np.abs(combo_matrix - combo_matrix[prev_idx]).sum(axis=1)
                score = emission_err + trans_penalty
            else:
                score = emission_err
            best_idx = int(np.argmin(score))
            prev_idx = best_idx
            for j, cat in enumerate(TARGET_CATEGORIES):
                out[cat][i] = combo_matrix[best_idx, j]

        out["residual"] = compute_residual(agg_w, out)
        return pd.DataFrame(out)


class _Seq2PointNet(nn.Module):
    def __init__(self, window_size: int = 19, num_targets: int = 4) -> None:
        super().__init__()
        self.conv = nn.Sequential(
            nn.Conv1d(1, 16, kernel_size=5, padding=2),
            nn.ReLU(),
            nn.Conv1d(16, 32, kernel_size=3, padding=1),
            nn.ReLU(),
            nn.AdaptiveAvgPool1d(1),
        )
        self.head = nn.Sequential(
            nn.Flatten(),
            nn.Linear(32, 32),
            nn.ReLU(),
            nn.Linear(32, num_targets),
            nn.ReLU(),
        )

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        return self.head(self.conv(x))


class Seq2PointNilmModel:
    """PyTorch 1D-CNN Seq2Point disaggregation model."""

    name = "seq2point"

    def __init__(self, window_size: int = 19, epochs: int = 15, lr: float = 1e-3) -> None:
        self.window_size = window_size if window_size % 2 == 1 else window_size + 1
        self.epochs = epochs
        self.lr = lr
        self.scale_w = 5000.0
        self.net = _Seq2PointNet(self.window_size, len(TARGET_CATEGORIES))

    def _make_windows(self, agg_w: np.ndarray) -> np.ndarray:
        pad = self.window_size // 2
        padded = np.pad(agg_w, (pad, pad), mode="edge") / self.scale_w
        windows = np.lib.stride_tricks.sliding_window_view(padded, self.window_size)
        return windows[:, None, :].astype(np.float32)

    def fit(self, agg_w: np.ndarray, gt_df: pd.DataFrame) -> "Seq2PointNilmModel":
        self.scale_w = max(float(np.max(agg_w)), 1000.0)
        x = torch.from_numpy(self._make_windows(agg_w))
        present_mask = torch.tensor(
            [1.0 if c in gt_df.columns else 0.0 for c in TARGET_CATEGORIES], dtype=torch.float32
        )
        y_np = (
            np.column_stack(
                [
                    gt_df[c].to_numpy(dtype=np.float32) if c in gt_df.columns else np.zeros(len(gt_df), dtype=np.float32)
                    for c in TARGET_CATEGORIES
                ]
            )
            / self.scale_w
        )
        y = torch.from_numpy(y_np)

        opt = torch.optim.Adam(self.net.parameters(), lr=self.lr)
        self.net.train()
        for _ in range(self.epochs):
            opt.zero_grad()
            pred = self.net(x)
            loss = (torch.abs(pred - y) * present_mask).sum() / torch.clamp(present_mask.sum() * len(y), min=1.0)
            loss.backward()
            opt.step()
        return self

    def predict(self, agg_w: np.ndarray) -> pd.DataFrame:
        self.net.eval()
        with torch.no_grad():
            x = torch.from_numpy(self._make_windows(agg_w))
            preds_np = self.net(x).numpy() * self.scale_w
        out = {cat: np.clip(preds_np[:, idx], 0.0, None) for idx, cat in enumerate(TARGET_CATEGORIES)}
        out["residual"] = compute_residual(agg_w, out)
        return pd.DataFrame(out)
