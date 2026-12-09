"""
Runs independent NILM and Forecasting experiments on the real IIITD COMBED dataset
(Academic Block) and saves JSON metric artifacts and PNG evaluation plots.

Usage (from backend/):
    python -m scripts.run_experiments
"""

from __future__ import annotations

import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from ml.evaluation.metrics import evaluate_nilm
from ml.forecasting.models import predict_next_day_24h, train_and_evaluate_forecasters
from ml.nilm.combed_adapter import load_iiitd_combed_building
from ml.nilm.models import FhmmNilmModel, Seq2PointNilmModel, ThresholdNilmModel
from ml.nilm.preprocessing import chronological_split


def main() -> None:
    backend_dir = Path(__file__).resolve().parents[1]
    combed_dir = backend_dir / "data" / "raw" / "combed" / "iiitd" / "Academic Block"
    results_dir = backend_dir / "experiments" / "results"
    plots_dir = backend_dir / "experiments" / "plots"
    results_dir.mkdir(parents=True, exist_ok=True)
    plots_dir.mkdir(parents=True, exist_ok=True)

    # ---------------------------------------------------------
    # PART 1: NILM EXPERIMENT (COMBED Academic Block, 30s)
    # ---------------------------------------------------------
    agg_df, gt_df, info = load_iiitd_combed_building(combed_dir, resample_freq="30s")
    agg_train, agg_test = chronological_split(agg_df, train_ratio=0.7)
    gt_train, gt_test = chronological_split(gt_df, train_ratio=0.7)

    nilm_models_out = {}
    pred_dfs = {}
    for model in (ThresholdNilmModel(), FhmmNilmModel(n_states=3, n_bg_states=4), Seq2PointNilmModel(epochs=35, batch_size=256)):
        model.fit(agg_train["total_power_w"].to_numpy(), gt_train)
        pred_test = model.predict(agg_test["total_power_w"].to_numpy())
        pred_dfs[model.name] = pred_test
        nilm_models_out[model.name] = evaluate_nilm(
            gt_test, pred_test, agg_test["total_power_w"].to_numpy(), on_threshold_w=200.0
        )

    nilm_summary = {
        "experiment_type": "nilm",
        "dataset_name": "COMBED (IIIT Delhi - Academic Block)",
        "data_provenance": "public_dataset",
        "sampling_interval": "30s",
        "train_range": {"start": str(agg_train["ts"].iloc[0]), "end": str(agg_train["ts"].iloc[-1]), "samples": len(agg_train)},
        "test_range": {"start": str(agg_test["ts"].iloc[0]), "end": str(agg_test["ts"].iloc[-1]), "samples": len(agg_test)},
        "available_categories": info["available_target_categories"],
        "missing_categories": info["missing_target_categories"],
        "mapped_channels": info["mapped_channels"],
        "unmapped_channels": info["unmapped_channels"],
        "models": nilm_models_out,
    }
    (results_dir / "nilm_combed_academic_block.json").write_text(json.dumps(nilm_summary, indent=2), encoding="utf-8")

    # 1. Model Comparison Plot (Category MAE + Overall MAE / Residual)
    cats = info["available_target_categories"]
    fig, axes = plt.subplots(1, 2, figsize=(12, 4.5))
    x = np.arange(len(cats))
    width = 0.25
    for idx, mname in enumerate(["threshold", "fhmm", "seq2point"]):
        maes = [nilm_models_out[mname]["per_category"][c]["mae_w"] for c in cats]
        axes[0].bar(x + idx * width, maes, width, label=mname)
    axes[0].set_xticks(x + width)
    axes[0].set_xticklabels(cats)
    axes[0].set_ylabel("MAE (Watts)")
    axes[0].set_title("COMBED Academic Block: Category MAE (Held-Out Test)")
    axes[0].legend()

    m_names = ["threshold", "fhmm", "seq2point"]
    overall_maes = [nilm_models_out[m]["overall_mae_w"] for m in m_names]
    axes[1].bar(m_names, overall_maes, color=["#f59e0b", "#3b82f6", "#10b981"])
    axes[1].set_ylabel("Overall MAE (Watts)")
    axes[1].set_title("Model Comparison: Overall MAE (Lower is Better)")
    plt.tight_layout()
    plt.savefig(plots_dir / "nilm_combed_academic_block.png", dpi=150)
    plt.close(fig)

    # 2-4. Per-Category Actual vs Predicted Plots (400-sample window = ~3.3 hours)
    sl = slice(0, min(400, len(gt_test)))
    for cat, title, fname in [
        ("ac", "AC Consumption: Actual vs. Predicted", "nilm_ac_actual_vs_pred.png"),
        ("lighting", "Lighting Consumption: Actual vs. Predicted", "nilm_lighting_actual_vs_pred.png"),
        ("lab_equipment", "Lab Equipment Consumption: Actual vs. Predicted", "nilm_lab_actual_vs_pred.png"),
    ]:
        f_cat, ax_cat = plt.subplots(figsize=(10, 4))
        ax_cat.plot(gt_test[cat].to_numpy()[sl] / 1000.0, label="Actual Ground Truth (kW)", color="black", linewidth=1.6)
        ax_cat.plot(pred_dfs["fhmm"][cat].to_numpy()[sl] / 1000.0, label="FHMM Pred (kW)", color="#3b82f6", alpha=0.85)
        ax_cat.plot(pred_dfs["seq2point"][cat].to_numpy()[sl] / 1000.0, label="Seq2Point Pred (kW)", color="#10b981", alpha=0.85)
        ax_cat.set_xlabel("30s Sample Index (Test Window)")
        ax_cat.set_ylabel("Power (kW)")
        ax_cat.set_title(title)
        ax_cat.legend()
        plt.tight_layout()
        plt.savefig(plots_dir / fname, dpi=150)
        plt.close(f_cat)

    # 5. Aggregate vs Estimated Category Loads & Residual Energy Over Time
    best_pred = pred_dfs["seq2point"] if nilm_models_out["seq2point"]["overall_mae_w"] <= nilm_models_out["fhmm"]["overall_mae_w"] else pred_dfs["fhmm"]
    best_name = "Seq2Point" if best_pred is pred_dfs["seq2point"] else "FHMM"
    f_agg, (ax_top, ax_bot) = plt.subplots(2, 1, figsize=(11, 6.5), sharex=True)
    agg_slice = agg_test["total_power_w"].to_numpy()[sl] / 1000.0
    ac_s = best_pred["ac"].to_numpy()[sl] / 1000.0
    li_s = best_pred["lighting"].to_numpy()[sl] / 1000.0
    la_s = best_pred["lab_equipment"].to_numpy()[sl] / 1000.0
    res_s = best_pred["residual"].to_numpy()[sl] / 1000.0
    ax_top.plot(agg_slice, label="Aggregate Mains (kW)", color="black", linewidth=1.5)
    ax_top.stackplot(np.arange(len(agg_slice)), ac_s, li_s, la_s, labels=["Est. AC", "Est. Lighting", "Est. Lab"], alpha=0.65)
    ax_top.set_ylabel("Power (kW)")
    ax_top.set_title(f"Aggregate Mains vs. Estimated Category Loads ({best_name})")
    ax_top.legend(loc="upper right")

    ax_bot.fill_between(np.arange(len(res_s)), res_s, color="#64748b", alpha=0.5, label="Unknown / Residual Load (kW)")
    ax_bot.set_xlabel("30s Sample Index (Test Window)")
    ax_bot.set_ylabel("Residual (kW)")
    ax_bot.set_title("Unknown / Residual Energy Over Time")
    ax_bot.legend(loc="upper right")
    plt.tight_layout()
    plt.savefig(plots_dir / "nilm_aggregate_vs_categories_and_residual.png", dpi=150)
    plt.close(f_agg)

    # ---------------------------------------------------------
    # PART 2: FORECASTING EXPERIMENT (COMBED Hourly Demand)
    # ---------------------------------------------------------
    hourly = (
        agg_df.assign(ts=pd.to_datetime(agg_df["ts"], utc=True))
        .set_index("ts")["total_power_w"]
        .resample("1h")
        .mean()
        .dropna()
        .div(1000.0)
        .reset_index()
        .rename(columns={"total_power_w": "kwh"})
    )
    test_hours = max(24, min(24 * 7, len(hourly) // 4))
    preds, fc_metrics, test_df = train_and_evaluate_forecasters(hourly, test_hours=test_hours)
    next_day = predict_next_day_24h(hourly)

    train_end_idx = len(hourly) - len(test_df) - 1
    fc_summary = {
        "experiment_type": "forecasting",
        "dataset_name": "COMBED (IIIT Delhi - Academic Block Hourly Mains)",
        "data_provenance": "public_dataset",
        "sampling_interval": "1h",
        "train_range": {"start": str(hourly["ts"].iloc[0]), "end": str(hourly["ts"].iloc[train_end_idx]), "hours": train_end_idx + 1},
        "test_range": {"start": str(test_df["ts"].iloc[0]), "end": str(test_df["ts"].iloc[-1]), "hours": len(test_df)},
        "models": fc_metrics,
        "next_day_24h_lightgbm_kwh": [
            {"hour": int(r["hour_of_day"]), "predicted_kwh": round(float(r["lightgbm_kwh"]), 2)}
            for _, r in next_day.iterrows()
        ],
    }
    (results_dir / "forecast_combed_academic_block.json").write_text(json.dumps(fc_summary, indent=2), encoding="utf-8")

    # Plot Actual vs Predicted Forecast
    fig2, ax2 = plt.subplots(figsize=(11, 4.5))
    ax2.plot(test_df["ts"], test_df["kwh"], label="Actual (kWh)", color="black", linewidth=1.8)
    ax2.plot(test_df["ts"], preds["seasonal_naive"], label="Seasonal Naive", linestyle="--", color="#f59e0b")
    ax2.plot(test_df["ts"], preds["random_forest"], label="Random Forest", color="#3b82f6", alpha=0.85)
    ax2.plot(test_df["ts"], preds["lightgbm"], label="LightGBM", color="#10b981", linewidth=1.5)
    ax2.set_ylabel("Hourly Energy (kWh)")
    ax2.set_title("COMBED Academic Block: Held-Out Next-Day Demand Forecasting")
    ax2.legend()
    plt.xticks(rotation=25)
    plt.tight_layout()
    plt.savefig(plots_dir / "forecast_combed_academic_block.png", dpi=150)
    plt.close(fig2)

    print("Experiments completed successfully.")
    print("NILM Residual Fractions:", {m: nilm_models_out[m]["residual_fraction"] for m in nilm_models_out})
    print("Forecast Metrics:", fc_metrics)


if __name__ == "__main__":
    main()
