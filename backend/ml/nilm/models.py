"""
NILM Disaggregation Models:
1. ThresholdNilmModel (Baseline with background offset)
2. FhmmNilmModel (Factorial HMM-style combinatorial disaggregation with explicit background state)
3. Seq2PointNilmModel (PyTorch 1D-CNN with temporal localization, mini-batching, and early stopping)

All models take ONLY aggregate power readings at inference time and preserve
explicit `residual_w` when aggregate consumption is not fully explained.
"""

from __future__ import annotations

from copy import deepcopy
from itertools import product
from typing import Dict, List

import numpy as np
import pandas as pd
import torch
import torch.nn as nn
from sklearn.cluster import KMeans
from torch.utils.data import DataLoader, TensorDataset

TARGET_CATEGORIES = ["ac", "lighting", "lab_equipment", "water_pump"]


def compute_residual(aggregate_w: np.ndarray, preds: Dict[str, np.ndarray]) -> np.ndarray:
    explained = np.zeros_like(aggregate_w, dtype=float)
    for cat in TARGET_CATEGORIES:
        explained += np.clip(preds[cat], 0.0, None)
    return np.maximum(0.0, aggregate_w - explained)


class ThresholdNilmModel:
    """Simple level-threshold baseline with learned background offset."""

    name = "threshold"

    def __init__(self, nominal_watts: Dict[str, float] | None = None) -> None:
        self.nominal = nominal_watts or {
            "ac": 1500.0,
            "lighting": 800.0,
            "lab_equipment": 2000.0,
            "water_pump": 1000.0,
        }
        self.active_categories: List[str] = list(TARGET_CATEGORIES)
        self.background_offset_w: float = 0.0

    def fit(self, agg_w: np.ndarray, gt_df: pd.DataFrame) -> "ThresholdNilmModel":
        self.active_categories = [c for c in TARGET_CATEGORIES if c in gt_df.columns]
        known_sum = np.zeros(len(gt_df), dtype=float)
        for cat in TARGET_CATEGORIES:
            if cat in gt_df.columns:
                vals = gt_df[cat].to_numpy(dtype=float)
                known_sum += vals
                active = vals[vals > 50.0]
                self.nominal[cat] = float(np.median(active)) if len(active) > 0 else 0.0
            else:
                self.nominal[cat] = 0.0
        bg = np.maximum(0.0, agg_w[: len(gt_df)] - known_sum)
        self.background_offset_w = float(np.median(bg))
        return self

    def predict(self, agg_w: np.ndarray) -> pd.DataFrame:
        n = len(agg_w)
        out = {cat: np.zeros(n, dtype=float) for cat in TARGET_CATEGORIES}
        ordered = sorted(self.active_categories, key=lambda c: self.nominal[c], reverse=True)
        for i, total in enumerate(agg_w):
            rem = max(0.0, float(total) - self.background_offset_w)
            for cat in ordered:
                nom = self.nominal[cat]
                if nom > 0.0 and rem >= 0.85 * nom:
                    out[cat][i] = nom
                    rem -= nom
        out["residual"] = compute_residual(agg_w, out)
        return pd.DataFrame(out)


class FhmmNilmModel:
    """
    Factorial HMM-style combinatorial state disaggregation with explicit
    unknown/background load states so unmetered building load is NOT forced
    into known appliances, and absent categories remain strictly 0.0 W.
    """

    name = "fhmm"

    def __init__(self, n_states: int = 3, n_bg_states: int = 4) -> None:
        self.n_states = n_states
        self.n_bg_states = n_bg_states
        self.active_categories: List[str] = list(TARGET_CATEGORIES)
        self.states: Dict[str, List[float]] = {
            "ac": [0.0, 1500.0, 3000.0],
            "lighting": [0.0, 800.0],
            "lab_equipment": [0.0, 1500.0, 2000.0],
            "water_pump": [0.0, 1000.0],
        }
        self.background_states: List[float] = [0.0]

    def fit(self, agg_w: np.ndarray, gt_df: pd.DataFrame) -> "FhmmNilmModel":
        self.active_categories = [c for c in TARGET_CATEGORIES if c in gt_df.columns]
        known_sum = np.zeros(len(gt_df), dtype=float)

        for cat in TARGET_CATEGORIES:
            if cat not in gt_df.columns:
                self.states[cat] = [0.0]
                continue
            vals = gt_df[cat].to_numpy(dtype=float)
            known_sum += vals
            if len(np.unique(vals)) >= self.n_states:
                km = KMeans(n_clusters=self.n_states, n_init="auto", random_state=42)
                km.fit(vals.reshape(-1, 1))
                centers = sorted([max(0.0, float(c[0])) for c in km.cluster_centers_])
                if centers[0] < 50.0:
                    centers[0] = 0.0
                self.states[cat] = centers
            else:
                self.states[cat] = sorted(list({0.0, float(np.median(vals))}))

        bg_w = np.maximum(0.0, agg_w[: len(gt_df)] - known_sum)
        if len(np.unique(bg_w)) >= self.n_bg_states:
            km_bg = KMeans(n_clusters=self.n_bg_states, n_init="auto", random_state=42)
            km_bg.fit(bg_w.reshape(-1, 1))
            self.background_states = sorted([max(0.0, float(c[0])) for c in km_bg.cluster_centers_])
        else:
            self.background_states = [float(np.median(bg_w))]
        return self

    def predict(self, agg_w: np.ndarray) -> pd.DataFrame:
        active = self.active_categories or TARGET_CATEGORIES
        state_lists = [self.states[c] for c in active] + [self.background_states]
        combos = list(product(*state_lists))
        combo_matrix = np.array(combos, dtype=float)  # (K, len(active) + 1)
        combo_sums = combo_matrix.sum(axis=1)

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
            for j, cat in enumerate(active):
                out[cat][i] = combo_matrix[best_idx, j]

        out["residual"] = compute_residual(agg_w, out)
        return pd.DataFrame(out)


class _Seq2PointNet(nn.Module):
    """1D-CNN preserving temporal/midpoint locality (no global average pooling)."""

    def __init__(self, window_size: int = 19, num_targets: int = 4) -> None:
        super().__init__()
        self.conv = nn.Sequential(
            nn.Conv1d(1, 24, kernel_size=5, padding=2),
            nn.ReLU(),
            nn.Conv1d(24, 32, kernel_size=3, padding=1),
            nn.ReLU(),
            nn.Flatten(),
        )
        self.head = nn.Sequential(
            nn.Linear(32 * window_size, 64),
            nn.ReLU(),
            nn.Linear(64, num_targets),
            nn.ReLU(),
        )

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        return self.head(self.conv(x))


class Seq2PointNilmModel:
    """
    PyTorch 1D-CNN Seq2Point disaggregation model with:
    - Mini-batch DataLoader training
    - Chronological internal validation split + early stopping
    - Deterministic seeding for reproducibility
    - Strict masking of absent target categories
    """

    name = "seq2point"

    def __init__(
        self,
        window_size: int = 19,
        epochs: int = 35,
        batch_size: int = 256,
        lr: float = 1e-3,
        patience: int = 6,
        seed: int = 42,
    ) -> None:
        self.window_size = window_size if window_size % 2 == 1 else window_size + 1
        self.epochs = epochs
        self.batch_size = batch_size
        self.lr = lr
        self.patience = patience
        self.seed = seed
        self.scale_w = 5000.0
        self.active_categories: List[str] = list(TARGET_CATEGORIES)
        self.is_trained: bool = False
        self.training_dataset: str | None = None
        self.checkpoint_path: str | None = None
        self.model_version: str = "seq2point-combed-v1"
        torch.manual_seed(self.seed)
        self.net = _Seq2PointNet(self.window_size, len(TARGET_CATEGORIES))

    def _make_windows(self, agg_w: np.ndarray) -> np.ndarray:
        pad = self.window_size // 2
        padded = np.pad(agg_w, (pad, pad), mode="edge") / self.scale_w
        windows = np.lib.stride_tricks.sliding_window_view(padded, self.window_size)
        return windows[:, None, :].astype(np.float32)

    def fit(self, agg_w: np.ndarray, gt_df: pd.DataFrame) -> "Seq2PointNilmModel":
        torch.manual_seed(self.seed)
        self.active_categories = [c for c in TARGET_CATEGORIES if c in gt_df.columns]
        self.scale_w = max(float(np.max(agg_w)), 1000.0)

        x_all = self._make_windows(agg_w)
        present_mask = torch.tensor(
            [1.0 if c in gt_df.columns else 0.0 for c in TARGET_CATEGORIES], dtype=torch.float32
        )
        y_all = (
            np.column_stack(
                [
                    gt_df[c].to_numpy(dtype=np.float32) if c in gt_df.columns else np.zeros(len(gt_df), dtype=np.float32)
                    for c in TARGET_CATEGORIES
                ]
            )
            / self.scale_w
        )

        # Chronological internal validation split (85% train, 15% val)
        split_idx = max(1, int(len(x_all) * 0.85))
        x_tr = torch.from_numpy(x_all[:split_idx])
        y_tr = torch.from_numpy(y_all[:split_idx])
        x_val = torch.from_numpy(x_all[split_idx:]) if split_idx < len(x_all) else x_tr
        y_val = torch.from_numpy(y_all[split_idx:]) if split_idx < len(x_all) else y_tr

        loader = DataLoader(TensorDataset(x_tr, y_tr), batch_size=self.batch_size, shuffle=True)
        opt = torch.optim.Adam(self.net.parameters(), lr=self.lr)
        denom = torch.clamp(present_mask.sum(), min=1.0)

        best_val = float("inf")
        best_state = deepcopy(self.net.state_dict())
        wait = 0

        for _ in range(self.epochs):
            self.net.train()
            for xb, yb in loader:
                opt.zero_grad()
                pred = self.net(xb)
                loss = (torch.abs(pred - yb) * present_mask).sum() / (denom * len(xb))
                loss.backward()
                opt.step()

            self.net.eval()
            with torch.no_grad():
                val_pred = self.net(x_val)
                val_loss = float((torch.abs(val_pred - y_val) * present_mask).sum() / (denom * len(x_val)))
            if val_loss < best_val - 1e-5:
                best_val = val_loss
                best_state = deepcopy(self.net.state_dict())
                wait = 0
            else:
                wait += 1
                if wait >= self.patience:
                    break

        self.net.load_state_dict(best_state)
        self.is_trained = True
        return self

    def save_checkpoint(self, path: str | Path, metadata: dict | None = None) -> Path:
        from pathlib import Path as _Path

        if not self.is_trained:
            raise RuntimeError("Refusing to save an untrained Seq2PointNilmModel checkpoint.")
        out_path = _Path(path)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        payload = {
            "model_name": self.name,
            "model_version": self.model_version,
            "window_size": self.window_size,
            "scale_w": self.scale_w,
            "active_categories": list(self.active_categories),
            "seed": self.seed,
            "training_dataset": self.training_dataset or "unknown",
            "state_dict": self.net.state_dict(),
            "metadata": metadata or {},
        }
        torch.save(payload, out_path)
        self.checkpoint_path = str(out_path)
        return out_path

    @classmethod
    def load_checkpoint(cls, path: str | Path) -> "Seq2PointNilmModel":
        from pathlib import Path as _Path

        ckpt_path = _Path(path)
        if not ckpt_path.exists():
            raise FileNotFoundError(f"Seq2Point checkpoint not found: {ckpt_path}")
        payload = torch.load(ckpt_path, map_location="cpu", weights_only=False)
        required = {"window_size", "scale_w", "active_categories", "state_dict"}
        missing = required - set(payload.keys())
        if missing:
            raise ValueError(f"Invalid Seq2Point checkpoint {ckpt_path}: missing keys {sorted(missing)}")

        model = cls(
            window_size=int(payload["window_size"]),
            seed=int(payload.get("seed", 42)),
        )
        model.scale_w = float(payload["scale_w"])
        model.active_categories = list(payload["active_categories"])
        model.model_version = str(payload.get("model_version", "seq2point-combed-v1"))
        model.training_dataset = str(payload.get("training_dataset", "COMBED (IIIT Delhi - Academic Block)"))
        model.net.load_state_dict(payload["state_dict"])
        model.net.eval()
        model.is_trained = True
        model.checkpoint_path = str(ckpt_path)
        return model

    def predict(self, agg_w: np.ndarray) -> pd.DataFrame:
        if not self.is_trained:
            raise RuntimeError(
                "Seq2PointNilmModel is not trained and no verified checkpoint was loaded. "
                "Refusing to run inference with random weights."
            )
        self.net.eval()
        with torch.no_grad():
            x = torch.from_numpy(self._make_windows(agg_w))
            preds_np = self.net(x).numpy() * self.scale_w
        out = {}
        for idx, cat in enumerate(TARGET_CATEGORIES):
            if cat in self.active_categories:
                out[cat] = np.clip(preds_np[:, idx], 0.0, None)
            else:
                out[cat] = np.zeros(len(agg_w), dtype=float)
        out["residual"] = compute_residual(agg_w, out)
        return pd.DataFrame(out)
