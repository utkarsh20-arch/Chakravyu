"""
rainfall_analytics.py — Phase 2.2: Statistical Distributions, District Comparisons & Anomaly Detection

Module Owner: Utkarsh (Module 2: Rainfall Intelligence & Weather Analytics)
Project: Chakravyu (HackOdisha, NIT Rourkela)

Computes per-district descriptive statistics (mean, median, std, skewness,
90th/95th/99th percentiles), parametric Z-scores, non-parametric IQR outlier
flags, and Scikit-learn IsolationForest multivariate rolling-window anomalies.
"""

from __future__ import annotations

import logging
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.stats import skew
from sklearn.ensemble import IsolationForest

logger = logging.getLogger(__name__)

PROJECT_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_PROCESSED_DIR = PROJECT_ROOT / "data" / "processed"

BASELINE_WINDOW_LABEL = "2018-01-01 to 2024-12-31 (7-Year Coastal Baseline)"


def _assign_season(month: int) -> str:
    """Classify calendar month into Indian meteorological seasons."""
    if month in (3, 4, 5):
        return "Pre-Monsoon"
    if month in (6, 7, 8, 9):
        return "Monsoon"
    if month in (10, 11):
        return "Post-Monsoon Cyclone"
    return "Winter"


def detect_rainfall_anomalies(clean_df: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    """
    Compute per-day multi-method statistical anomalies and per-district summary tables.

    Returns:
        Tuple of (anomalies_df, district_summary_df).
    """
    if clean_df.empty:
        return pd.DataFrame(), pd.DataFrame()

    df = clean_df.copy()
    df["_dt"] = pd.to_datetime(df["date"])
    df = df.sort_values(["district", "_dt"]).reset_index(drop=True)
    df["season"] = df["_dt"].dt.month.map(_assign_season)

    enriched_frames: list[pd.DataFrame] = []
    summary_rows: list[dict] = []

    for district, grp in df.groupby("district", sort=True):
        g = grp.copy()
        vals = g["rainfall_mm"].to_numpy(dtype=float)

        mean_val = float(np.mean(vals))
        median_val = float(np.median(vals))
        std_val = float(np.std(vals, ddof=1)) if len(vals) > 1 else 0.0
        skew_val = float(skew(vals, bias=False)) if len(vals) > 2 and std_val > 0 else 0.0

        p90 = float(np.percentile(vals, 90))
        p95 = float(np.percentile(vals, 95))
        p99 = float(np.percentile(vals, 99))

        q1 = float(np.percentile(vals, 25))
        q3 = float(np.percentile(vals, 75))
        iqr = q3 - q1
        iqr_upper = q3 + 1.5 * iqr

        z_scores = (vals - mean_val) / std_val if std_val > 0 else np.zeros_like(vals)
        g["z_score"] = np.round(z_scores, 3)
        g["is_z_anomaly"] = g["z_score"] > 2.0
        g["is_iqr_anomaly"] = g["rainfall_mm"] > iqr_upper
        g["is_p95_anomaly"] = g["rainfall_mm"] > p95

        # Rolling 3-day and 7-day cumulative windows for IsolationForest
        g["rolling_3d_mm"] = g["rainfall_mm"].rolling(window=3, min_periods=1).sum().round(3)
        g["rolling_7d_mm"] = g["rainfall_mm"].rolling(window=7, min_periods=1).sum().round(3)

        if len(g) >= 20 and std_val > 0:
            features = g[["rainfall_mm", "rolling_3d_mm", "rolling_7d_mm"]].to_numpy()
            iso = IsolationForest(contamination=0.03, random_state=42)
            preds = iso.fit_predict(features)
            g["is_isoforest_anomaly"] = preds == -1
        else:
            g["is_isoforest_anomaly"] = False

        g["epistemic_label"] = f"Statistical Anomaly (Derived) | Baseline: {BASELINE_WINDOW_LABEL}"

        z_days = int(g["is_z_anomaly"].sum())
        iqr_days = int(g["is_iqr_anomaly"].sum())
        iso_days = int(g["is_isoforest_anomaly"].sum())
        anomaly_rate = round(100.0 * z_days / len(g), 2)

        if anomaly_rate >= 4.0:
            flag = "High Extreme-Event Frequency"
        elif anomaly_rate >= 3.0:
            flag = "Elevated Extreme-Event Frequency"
        else:
            flag = "Moderate Baseline"

        summary_rows.append(
            {
                "district": str(district),
                "total_days": int(len(g)),
                "mean_mm": round(mean_val, 2),
                "median_mm": round(median_val, 2),
                "std_mm": round(std_val, 2),
                "skewness": round(skew_val, 2),
                "p90_mm": round(p90, 2),
                "p95_mm": round(p95, 2),
                "p99_mm": round(p99, 2),
                "max_mm": round(float(np.max(vals)), 2),
                "iqr_upper_mm": round(iqr_upper, 2),
                "z_anomaly_days": z_days,
                "iqr_anomaly_days": iqr_days,
                "isoforest_anomaly_days": iso_days,
                "z_anomaly_rate_pct": anomaly_rate,
                "rainfall_anomaly_flag": flag,
                "baseline_window": BASELINE_WINDOW_LABEL,
            }
        )
        enriched_frames.append(g.drop(columns=["_dt"]))

    anomalies_df = pd.concat(enriched_frames, ignore_index=True)
    summary_df = pd.DataFrame(summary_rows).sort_values("max_mm", ascending=False).reset_index(drop=True)
    return anomalies_df, summary_df


def run_rainfall_analytics(
    processed_dir: Path = DEFAULT_PROCESSED_DIR,
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Load cleaned Parquet rainfall dataset and export anomaly + district summary CSVs."""
    clean_df = pd.read_parquet(processed_dir / "rainfall_clean.parquet")
    anomalies_df, summary_df = detect_rainfall_anomalies(clean_df)

    anomalies_df.to_csv(processed_dir / "rainfall_anomalies.csv", index=False)
    summary_df.to_csv(processed_dir / "district_rainfall_summary.csv", index=False)
    return anomalies_df, summary_df


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(levelname)s: %(message)s")
    anomalies, summary = run_rainfall_analytics()
    print(f"Computed rainfall anomalies across {len(anomalies)} daily records.")
    print(
        summary[
            ["district", "mean_mm", "p95_mm", "max_mm", "skewness", "z_anomaly_days", "rainfall_anomaly_flag"]
        ].to_string(index=False)
    )
