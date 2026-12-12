"""
rainfall_cleaner.py — Phase 2.1: Rainfall Dataset Exploration, Cleaning & Validation

Module Owner: Utkarsh (Module 2: Rainfall Intelligence & Weather Analytics)
Project: Chakravyu (HackOdisha, NIT Rourkela)

Ingests daily district-level precipitation observations, normalizes sentinel
values (e.g., -999, Trace), enforces non-negative floating-point millimeters
(rainfall_mm >= 0), maps district names to canonical keys matching
odisha_coastal_districts.geojson, and exports Parquet/CSV + quality audit JSON.
"""

from __future__ import annotations

import json
import logging
from pathlib import Path

import numpy as np
import pandas as pd

from src.modules.infra_cleaner import CANONICAL_DISTRICT_MAP, STUDY_DISTRICTS

logger = logging.getLogger(__name__)

PROJECT_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_RAW_DIR = PROJECT_ROOT / "data" / "raw"
DEFAULT_PROCESSED_DIR = PROJECT_ROOT / "data" / "processed"

CLEAN_RAINFALL_COLUMNS: list[str] = [
    "district",
    "date",
    "rainfall_mm",
    "is_imputed",
    "data_source",
]


def _coerce_rainfall_series(raw_series: pd.Series) -> tuple[pd.Series, pd.Series]:
    """Coerce raw precipitation values (including 'Trace' and negative sentinels) to >= 0.0."""
    s = raw_series.astype(str).str.strip()
    is_trace = s.str.lower().isin(["trace", "t", "tr"])
    numeric = pd.to_numeric(raw_series, errors="coerce")
    numeric = numeric.where(~is_trace, 0.05)

    # Sentinel negatives (e.g. -999, -99.9) become NaN for transparent imputation
    invalid_mask = numeric.isna() | (numeric < 0.0)
    cleaned = numeric.where(~invalid_mask, np.nan)
    return cleaned.astype(float), invalid_mask


def clean_rainfall_dataframe(raw_df: pd.DataFrame) -> tuple[pd.DataFrame, dict]:
    """Clean and validate a raw district daily rainfall DataFrame."""
    df = raw_df.copy()

    # Standardize district names via canonical mapping
    df["district"] = df["district"].astype(str).str.strip().map(
        lambda x: CANONICAL_DISTRICT_MAP.get(x, x)
    )
    df = df[df["district"].isin(STUDY_DISTRICTS)].copy()

    df["date"] = pd.to_datetime(df["date"], utc=False, errors="coerce")
    df = df.dropna(subset=["date"]).copy()

    coerced, invalid_mask = _coerce_rainfall_series(df["rainfall_mm"])
    df["rainfall_mm"] = coerced
    df["is_imputed"] = invalid_mask

    # Sort monotonically per district and interpolate/zero-fill short gaps transparently
    df = df.sort_values(["district", "date"]).drop_duplicates(subset=["district", "date"]).reset_index(drop=True)
    df["rainfall_mm"] = (
        df.groupby("district")["rainfall_mm"]
        .transform(lambda s: s.interpolate(method="linear", limit=3).fillna(0.0))
        .clip(lower=0.0)
        .round(3)
    )

    df["date"] = df["date"].dt.strftime("%Y-%m-%d")
    df["data_source"] = "Historical Observation / Reanalysis (Open-Meteo ERA5, 2018-2024)"

    clean_df = df[CLEAN_RAINFALL_COLUMNS].reset_index(drop=True)
    audit = {
        "total_records": int(len(clean_df)),
        "districts_covered": sorted(clean_df["district"].unique().tolist()),
        "date_min": str(clean_df["date"].min()) if not clean_df.empty else "",
        "date_max": str(clean_df["date"].max()) if not clean_df.empty else "",
        "imputed_records": int(clean_df["is_imputed"].sum()),
        "negative_values_remaining": int((clean_df["rainfall_mm"] < 0).sum()),
    }
    return clean_df, audit


def run_rainfall_cleaner(
    raw_dir: Path = DEFAULT_RAW_DIR,
    processed_dir: Path = DEFAULT_PROCESSED_DIR,
) -> tuple[pd.DataFrame, dict]:
    """Load raw Odisha rainfall CSV, clean, and export Parquet, CSV, and audit JSON."""
    processed_dir.mkdir(parents=True, exist_ok=True)
    raw_df = pd.read_csv(raw_dir / "odisha_rainfall_raw.csv")
    clean_df, audit = clean_rainfall_dataframe(raw_df)

    clean_df.to_parquet(processed_dir / "rainfall_clean.parquet", index=False)
    clean_df.to_csv(processed_dir / "rainfall_clean.csv", index=False)
    (processed_dir / "rainfall_quality_audit.json").write_text(
        json.dumps(audit, indent=2), encoding="utf-8"
    )
    return clean_df, audit


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(levelname)s: %(message)s")
    df, audit = run_rainfall_cleaner()
    print(f"Cleaned {len(df)} rainfall records across {len(audit['districts_covered'])} districts.")
    print("Audit:", json.dumps(audit, indent=2))
