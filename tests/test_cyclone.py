"""
test_cyclone.py — Automated Pytest Verification for Module 3 (Utkarsh)

Verifies Phase 3.1, 3.2, and 3.3 deliverables:
- Valid latitude (-90..90), longitude (-180..180), chronological iso_time, non-null basin tags
- Vectorized Haversine distance accuracy against known geodesic benchmarks (< 0.1 km)
- Valid Plotly Figure and Folium Map instantiation for single-storm and cross-basin modes
"""

from __future__ import annotations

import sys
from pathlib import Path

import folium
import geopandas as gpd
import pandas as pd
import plotly.graph_objects as go

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from src.modules.cyclone_analytics import haversine_km
from src.modules.cyclone_api import (
    compute_storm_district_proximity,
    get_cyclone_track_map,
    get_multi_basin_comparison_fig,
    get_wind_pressure_lifecycle_fig,
)
from src.modules.cyclone_loader import CLEAN_TRACK_COLUMNS, CURATED_COHORT

PROCESSED_DIR = PROJECT_ROOT / "data" / "processed"
TRACKS_CSV = PROCESSED_DIR / "cyclone_tracks_clean.csv"
TRACKS_GEOJSON = PROCESSED_DIR / "cyclone_tracks_clean.geojson"
STEPS_CSV = PROCESSED_DIR / "cyclone_track_steps.csv"
SUMMARY_CSV = PROCESSED_DIR / "cyclone_events_summary.csv"


def test_cyclone_processed_outputs_exist():
    assert TRACKS_CSV.exists()
    assert TRACKS_GEOJSON.exists()
    assert STEPS_CSV.exists()
    assert SUMMARY_CSV.exists()


def test_track_coordinates_chronology_and_basin_integrity():
    df = pd.read_csv(
        TRACKS_CSV,
        keep_default_na=False,
        na_values=["", "NaN", "nan", "NULL", "null"],
    )
    assert list(df.columns) == CLEAN_TRACK_COLUMNS
    assert len(df) > 0

    assert df["lat"].between(-90.0, 90.0).all()
    assert df["lon"].between(-180.0, 180.0).all()
    assert df["basin"].notna().all()
    assert set(df["sid"].unique()) == {s.sid for s in CURATED_COHORT}

    # Verify chronological iso_time sorting per storm
    for _, group in df.groupby("sid"):
        times = pd.to_datetime(group["iso_time"], utc=True)
        assert times.is_monotonic_increasing


def test_haversine_geodesic_benchmark():
    # Equator 1 degree longitude: R * radians(1) = 6371 * pi / 180 = 111.1949 km
    d_eq = float(haversine_km(0.0, 0.0, 0.0, 1.0))
    assert abs(d_eq - 111.1949) < 0.1

    # Bhubaneswar (20.2961 N, 85.8245 E) to Puri (19.8135 N, 85.8312 E) ~ 53.66 km
    d_odisha = float(haversine_km(20.2961, 85.8245, 19.8135, 85.8312))
    assert abs(d_odisha - 53.67) < 0.5

    # Zero distance for identical points
    assert float(haversine_km(19.8, 85.8, 19.8, 85.8)) == 0.0


def test_events_summary_and_api_visualizations():
    steps_df = pd.read_csv(
        STEPS_CSV,
        keep_default_na=False,
        na_values=["", "NaN", "nan", "NULL", "null"],
    )
    summary_df = pd.read_csv(
        SUMMARY_CSV,
        keep_default_na=False,
        na_values=["", "NaN", "nan", "NULL", "null"],
    )
    tracks_gdf = gpd.read_file(TRACKS_GEOJSON)

    assert len(summary_df) == len(CURATED_COHORT)
    assert (summary_df["total_track_length_km"] > 0).all()
    assert (summary_df["duration_hours"] > 0).all()

    # Single-storm mode
    fani_sid = "2019116N02090"
    fig_single = get_wind_pressure_lifecycle_fig(steps_df, sids=[fani_sid])
    assert isinstance(fig_single, go.Figure)
    assert len(fig_single.data) == 2

    # Cross-basin comparison mode
    fig_multi = get_wind_pressure_lifecycle_fig(steps_df, sids=[fani_sid, "2022266N12294"])
    assert isinstance(fig_multi, go.Figure)
    assert len(fig_multi.data) == 4

    fig_bar = get_multi_basin_comparison_fig(summary_df, metric="min_pressure_hpa")
    assert isinstance(fig_bar, go.Figure)
    assert len(fig_bar.data) == 1

    fmap = get_cyclone_track_map(steps_df, tracks_gdf, sids=[fani_sid])
    assert isinstance(fmap, folium.Map)

    # Storm-to-district proximity integration
    districts_path = PROCESSED_DIR / "odisha_coastal_districts.geojson"
    if districts_path.exists():
        districts_gdf = gpd.read_file(districts_path)
        prox = compute_storm_district_proximity(steps_df, districts_gdf, basin_filter="NI")
        assert not prox.empty
        assert (prox["min_centroid_distance_km"] >= 0).all()
