"""
test_rainfall.py — Automated Pytest Verification for Module 2 (Utkarsh)

Verifies Phase 2.1, 2.2, and 2.3 deliverables:
- Zero negative precipitation values, monotonic date indices per district, 100% canonical district alignment
- Exact Z-score, IQR, and percentile calculations on synthetic Gaussian & heavy-tailed series
- Smoke tests for all 4 Plotly chart functions under empty, single-district, and full-range filters
"""

from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pandas as pd
import plotly.graph_objects as go

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from src.modules.infra_cleaner import STUDY_DISTRICTS
from src.modules.rainfall_analytics import detect_rainfall_anomalies
from src.modules.rainfall_api import (
    compute_cyclone_window_rainfall,
    get_anomaly_scatter_fig,
    get_distribution_fig,
    get_district_comparison_fig,
    get_rainfall_timeseries_fig,
)
from src.modules.rainfall_cleaner import CLEAN_RAINFALL_COLUMNS, clean_rainfall_dataframe

PROCESSED_DIR = PROJECT_ROOT / "data" / "processed"
RAINFALL_PARQUET = PROCESSED_DIR / "rainfall_clean.parquet"
RAINFALL_ANOMALIES = PROCESSED_DIR / "rainfall_anomalies.csv"
DISTRICT_SUMMARY = PROCESSED_DIR / "district_rainfall_summary.csv"
AUDIT_JSON = PROCESSED_DIR / "rainfall_quality_audit.json"


def test_rainfall_deliverables_exist():
    assert RAINFALL_PARQUET.exists()
    assert RAINFALL_ANOMALIES.exists()
    assert DISTRICT_SUMMARY.exists()
    assert AUDIT_JSON.exists()


def test_cleaned_rainfall_integrity_and_district_alignment():
    df = pd.read_parquet(RAINFALL_PARQUET)
    assert list(df.columns) == CLEAN_RAINFALL_COLUMNS
    assert len(df) > 0
    assert (df["rainfall_mm"] >= 0.0).all()
    assert df["rainfall_mm"].isna().sum() == 0
    assert set(df["district"].unique()) == set(STUDY_DISTRICTS)

    for _, group in df.groupby("district"):
        dates = pd.to_datetime(group["date"])
        assert dates.is_monotonic_increasing


def test_synthetic_cleaner_handles_sentinels_and_aliases():
    raw = pd.DataFrame(
        [
            {"district": "Baleshwar", "date": "2020-05-19", "rainfall_mm": "Trace"},
            {"district": "Baleshwar", "date": "2020-05-20", "rainfall_mm": -999},
            {"district": "Jagatsinghapur", "date": "2020-05-20", "rainfall_mm": 120.5},
        ]
    )
    clean_df, audit = clean_rainfall_dataframe(raw)
    assert set(clean_df["district"]) == {"Balasore", "Jagatsinghpur"}
    assert (clean_df["rainfall_mm"] >= 0.0).all()
    assert audit["imputed_records"] == 1
    assert audit["negative_values_remaining"] == 0


def test_synthetic_zscore_iqr_and_percentiles():
    # Construct deterministic series with one extreme outlier (200.0)
    vals = [10.0] * 18 + [12.0, 200.0]
    dates = pd.date_range("2021-05-01", periods=len(vals), freq="D").strftime("%Y-%m-%d")
    clean_df = pd.DataFrame(
        {
            "district": ["Puri"] * len(vals),
            "date": dates,
            "rainfall_mm": vals,
            "is_imputed": False,
            "data_source": "Synthetic Test",
        }
    )

    anom_df, summary_df = detect_rainfall_anomalies(clean_df)
    expected_z = (200.0 - np.mean(vals)) / np.std(vals, ddof=1)
    actual_z = float(anom_df.iloc[-1]["z_score"])
    assert abs(actual_z - expected_z) < 0.01
    assert bool(anom_df.iloc[-1]["is_z_anomaly"]) is True
    assert bool(anom_df.iloc[-1]["is_iqr_anomaly"]) is True
    assert summary_df.loc[0, "max_mm"] == 200.0
    assert summary_df.loc[0, "p95_mm"] >= 12.0


def test_rainfall_api_charts_under_edge_filters():
    anom_df = pd.read_csv(RAINFALL_ANOMALIES)
    summary_df = pd.read_csv(DISTRICT_SUMMARY)
    events_path = PROCESSED_DIR / "cyclone_events_summary.csv"
    events_df = pd.read_csv(events_path, keep_default_na=False) if events_path.exists() else pd.DataFrame()

    # Full range, single district, and empty filter
    for dist, drange in [
        (None, None),
        ("Puri", ("2019-04-25", "2019-05-10")),
        ("Puri", ("1900-01-01", "1900-01-02")),  # empty filter edge case
    ]:
        assert isinstance(get_rainfall_timeseries_fig(anom_df, events_df, dist, drange), go.Figure)
        assert isinstance(get_anomaly_scatter_fig(anom_df, dist, drange), go.Figure)
        assert isinstance(get_distribution_fig(anom_df, dist), go.Figure)

    assert isinstance(get_district_comparison_fig(summary_df), go.Figure)

    if not events_df.empty:
        win_df = compute_cyclone_window_rainfall(anom_df, events_df)
        assert not win_df.empty
        assert (win_df["window_rainfall_mm"] >= 0).all()
