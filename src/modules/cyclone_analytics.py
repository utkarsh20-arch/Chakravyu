"""
cyclone_analytics.py — Phase 3.2: Storm Kinematics, Intensity & Multi-Basin Analytics

Module Owner: Utkarsh (Module 3: Global Cyclone & Hurricane Intelligence)
Project: Chakravyu (HackOdisha, NIT Rourkela)

Computes vectorized great-circle Haversine step distances, translational forward
speeds, storm durations, time-to-peak intensification, minimum central pressure,
and landfall detection across the curated multi-basin storm cohort.
"""

from __future__ import annotations

import logging
from pathlib import Path

import numpy as np
import pandas as pd

logger = logging.getLogger(__name__)

PROJECT_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_PROCESSED_DIR = PROJECT_ROOT / "data" / "processed"

EARTH_RADIUS_KM = 6371.0


def haversine_km(
    lat1: np.ndarray | float,
    lon1: np.ndarray | float,
    lat2: np.ndarray | float,
    lon2: np.ndarray | float,
) -> np.ndarray | float:
    """Compute vectorized great-circle Haversine distance in kilometers."""
    lat1_r = np.radians(lat1)
    lon1_r = np.radians(lon1)
    lat2_r = np.radians(lat2)
    lon2_r = np.radians(lon2)

    dlat = lat2_r - lat1_r
    dlon = lon2_r - lon1_r

    a = np.sin(dlat / 2.0) ** 2 + np.cos(lat1_r) * np.cos(lat2_r) * np.sin(dlon / 2.0) ** 2
    c = 2.0 * np.arcsin(np.sqrt(np.clip(a, 0.0, 1.0)))
    return EARTH_RADIUS_KM * c


def compute_track_kinematics(tracks_df: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    """
    Enrich track steps with Haversine kinematics and aggregate per-storm lifecycle summaries.

    Returns:
        Tuple of (step_enriched_df, events_summary_df).
    """
    if tracks_df.empty:
        return pd.DataFrame(), pd.DataFrame()

    step_frames: list[pd.DataFrame] = []
    summary_rows: list[dict] = []

    for sid, group in tracks_df.groupby("sid", sort=False):
        df = group.copy()
        df["_dt"] = pd.to_datetime(df["iso_time"], utc=True)
        df = df.sort_values("_dt").reset_index(drop=True)

        lat = df["lat"].to_numpy(dtype=float)
        lon = df["lon"].to_numpy(dtype=float)

        step_dist = np.zeros(len(df), dtype=float)
        dt_hours = np.zeros(len(df), dtype=float)
        speed_kmh = np.zeros(len(df), dtype=float)

        if len(df) > 1:
            step_dist[1:] = haversine_km(lat[:-1], lon[:-1], lat[1:], lon[1:])
            dt_hours[1:] = (df["_dt"].iloc[1:].to_numpy() - df["_dt"].iloc[:-1].to_numpy()) / np.timedelta64(1, "h")
            valid_dt = dt_hours > 0
            speed_kmh[valid_dt] = step_dist[valid_dt] / dt_hours[valid_dt]

        df["step_distance_km"] = np.round(step_dist, 3)
        df["dt_hours"] = np.round(dt_hours, 2)
        df["translational_speed_kmh"] = np.round(speed_kmh, 2)

        # Peak intensity timestamp (prefer max 1-min wind, tie-break with min pressure)
        if df["wind_kt_1min_eq"].notna().any():
            peak_idx = int(df["wind_kt_1min_eq"].idxmax())
        elif df["pressure_hpa"].notna().any():
            peak_idx = int(df["pressure_hpa"].idxmin())
        else:
            peak_idx = 0

        peak_time = df.loc[peak_idx, "_dt"]
        df["hours_from_peak"] = np.round((df["_dt"] - peak_time).dt.total_seconds() / 3600.0, 1)

        # Landfall detection via DIST2LAND == 0
        landfall_mask = df["dist2land_km"].fillna(9999) <= 0.0
        has_landfall = bool(landfall_mask.any())
        landfall_time = (
            str(df.loc[landfall_mask, "iso_time"].iloc[0]) if has_landfall else ""
        )

        start_time = df["_dt"].iloc[0]
        end_time = df["_dt"].iloc[-1]
        duration_hours = float((end_time - start_time).total_seconds() / 3600.0)
        time_to_peak_hours = float((peak_time - start_time).total_seconds() / 3600.0)

        moving_speeds = speed_kmh[dt_hours > 0]
        first = df.iloc[0]
        summary_rows.append(
            {
                "sid": str(sid),
                "name": str(first["name"]),
                "season": int(first["season"]),
                "basin": str(first["basin"]),
                "subbasin": str(first["subbasin"]),
                "cohort_group": str(first["cohort_group"]),
                "start_time": str(first["iso_time"]),
                "end_time": str(df["iso_time"].iloc[-1]),
                "duration_hours": round(duration_hours, 1),
                "total_track_length_km": round(float(step_dist.sum()), 2),
                "avg_speed_kmh": round(float(moving_speeds.mean()) if len(moving_speeds) else 0.0, 2),
                "peak_speed_kmh": round(float(moving_speeds.max()) if len(moving_speeds) else 0.0, 2),
                "peak_wind_kt": round(float(df["wind_kt"].max()), 1) if df["wind_kt"].notna().any() else np.nan,
                "peak_wind_1min_eq_kt": round(float(df["wind_kt_1min_eq"].max()), 1) if df["wind_kt_1min_eq"].notna().any() else np.nan,
                "min_pressure_hpa": round(float(df["pressure_hpa"].min()), 1) if df["pressure_hpa"].notna().any() else np.nan,
                "peak_intensity_time": str(df.loc[peak_idx, "iso_time"]),
                "time_to_peak_hours": round(time_to_peak_hours, 1),
                "has_landfall": has_landfall,
                "landfall_time": landfall_time,
                "min_dist2land_km": round(float(df["dist2land_km"].min()), 1) if df["dist2land_km"].notna().any() else np.nan,
                "data_source": str(first["data_source"]),
            }
        )
        step_frames.append(df.drop(columns=["_dt"]))

    steps_df = pd.concat(step_frames, ignore_index=True)
    summary_df = pd.DataFrame(summary_rows)
    return steps_df, summary_df


def run_cyclone_analytics(
    processed_dir: Path = DEFAULT_PROCESSED_DIR,
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Load clean tracks, compute kinematics, and export summary + step-enriched CSVs."""
    tracks_df = pd.read_csv(
        processed_dir / "cyclone_tracks_clean.csv",
        keep_default_na=False,
        na_values=["", "NaN", "nan", "NULL", "null"],
    )
    steps_df, summary_df = compute_track_kinematics(tracks_df)

    steps_df.to_csv(processed_dir / "cyclone_track_steps.csv", index=False)
    summary_df.to_csv(processed_dir / "cyclone_events_summary.csv", index=False)
    return steps_df, summary_df


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(levelname)s: %(message)s")
    steps, summary = run_cyclone_analytics()
    print(f"Computed kinematics for {len(summary)} storms ({len(steps)} synoptic steps).")
    print(
        summary[
            ["name", "season", "basin", "duration_hours", "total_track_length_km", "peak_wind_1min_eq_kt", "min_pressure_hpa", "has_landfall"]
        ].to_string(index=False)
    )
