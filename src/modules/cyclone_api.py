"""
cyclone_api.py — Phase 3.3: Cyclone Proximity Indicators & Visualization Backend API

Module Owner: Utkarsh (Module 3: Global Cyclone & Hurricane Intelligence)
Project: Chakravyu (HackOdisha, NIT Rourkela)

Provides frontend-ready Plotly figures, Folium trajectory maps, and storm-to-district
Haversine proximity tables for Ritika's Cyclone/Hurricane Explorer page.
"""

from __future__ import annotations

from pathlib import Path
from typing import Iterable

import folium
import geopandas as gpd
import pandas as pd
import plotly.graph_objects as go
from plotly.subplots import make_subplots

from src.modules.cyclone_analytics import haversine_km

PROJECT_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_PROCESSED_DIR = PROJECT_ROOT / "data" / "processed"
EPISTEMIC_SUBTITLE = "Historical Observation (NOAA IBTrACS v04r01) | Wind normalized to 1-min eq. where noted"


def _wind_to_color(wind_kt: float | None) -> str:
    """Map sustained wind (knots) to Saffir-Simpson / severe cyclonic intensity color."""
    if wind_kt is None or pd.isna(wind_kt):
        return "#636363"
    if wind_kt >= 113:  # Cat 4-5 / Super Cyclone
        return "#a50f15"
    if wind_kt >= 83:   # Cat 2-3 / Extremely Severe
        return "#de2d26"
    if wind_kt >= 64:   # Cat 1 / Very Severe
        return "#fb6a4a"
    if wind_kt >= 34:   # Tropical Storm / Cyclonic Storm
        return "#fe9929"
    return "#3182bd"      # Depression


def compute_storm_district_proximity(
    steps_df: pd.DataFrame,
    districts_gdf: gpd.GeoDataFrame,
    basin_filter: str = "NI",
) -> pd.DataFrame:
    """Compute minimum Haversine distance (km) from regional storms to Odisha district centroids."""
    regional = steps_df[steps_df["basin"] == basin_filter] if basin_filter else steps_df
    if regional.empty or districts_gdf.empty:
        return pd.DataFrame(columns=["sid", "name", "district", "min_centroid_distance_km"])

    districts_wgs = districts_gdf.to_crs("EPSG:4326")
    centroids_metric = districts_wgs.to_crs("EPSG:32645").geometry.centroid.to_crs("EPSG:4326")

    rows: list[dict] = []
    for (sid, name), group in regional.groupby(["sid", "name"]):
        storm_lats = group["lat"].to_numpy(dtype=float)
        storm_lons = group["lon"].to_numpy(dtype=float)

        for district, pt in zip(districts_wgs["district"], centroids_metric):
            dists = haversine_km(storm_lats, storm_lons, float(pt.y), float(pt.x))
            rows.append(
                {
                    "sid": str(sid),
                    "name": str(name),
                    "district": str(district),
                    "min_centroid_distance_km": round(float(dists.min()), 2),
                }
            )

    return pd.DataFrame(rows).sort_values(["name", "min_centroid_distance_km"]).reset_index(drop=True)


def get_wind_pressure_lifecycle_fig(
    steps_df: pd.DataFrame,
    sids: Iterable[str] | None = None,
) -> go.Figure:
    """Return a dual-axis Plotly figure comparing pressure drop and wind lifecycle aligned around peak."""
    df = steps_df.copy()
    if sids is not None:
        sid_list = list(sids)
        if sid_list:
            df = df[df["sid"].isin(sid_list)]

    fig = make_subplots(specs=[[{"secondary_y": True}]])
    if df.empty:
        fig.update_layout(title="No storm data selected")
        return fig

    for (sid, name), group in df.groupby(["sid", "name"], sort=False):
        ordered = group.sort_values("hours_from_peak")
        label = f"{name} ({int(ordered['season'].iloc[0])})"
        fig.add_trace(
            go.Scatter(
                x=ordered["hours_from_peak"],
                y=ordered["pressure_hpa"],
                mode="lines",
                name=f"{label} — Pressure (hPa)",
            ),
            secondary_y=False,
        )
        fig.add_trace(
            go.Scatter(
                x=ordered["hours_from_peak"],
                y=ordered["wind_kt_1min_eq"],
                mode="lines",
                line=dict(dash="dot"),
                name=f"{label} — Wind (kt, 1-min eq.)",
            ),
            secondary_y=True,
        )

    fig.update_layout(
        title=f"Cyclone & Hurricane Lifecycle Evolution<br><sup>{EPISTEMIC_SUBTITLE}</sup>",
        xaxis_title="Hours Relative to Peak Intensity (0h = Peak)",
        hovermode="x unified",
        template="plotly_white",
    )
    fig.update_yaxes(title_text="Minimum Central Pressure (hPa)", secondary_y=False)
    fig.update_yaxes(title_text="Sustained Wind (kt, 1-min eq.)", secondary_y=True)
    return fig


def get_multi_basin_comparison_fig(
    summary_df: pd.DataFrame,
    metric: str = "peak_wind_1min_eq_kt",
) -> go.Figure:
    """Return a multi-basin horizontal bar comparison chart for key kinematic/intensity metrics."""
    metric_labels = {
        "peak_wind_1min_eq_kt": "Peak Sustained Wind (kt, 1-min eq.)",
        "min_pressure_hpa": "Minimum Central Pressure (hPa)",
        "total_track_length_km": "Total Track Length (km)",
        "duration_hours": "Total Storm Duration (hours)",
        "avg_speed_kmh": "Average Translational Speed (km/h)",
    }
    if summary_df.empty or metric not in summary_df.columns:
        return go.Figure().update_layout(title="No comparison data available")

    ordered = summary_df.sort_values(metric, ascending=(metric == "min_pressure_hpa"))
    labels = [f"{r['name']} ({int(r['season'])}) [{r['basin']}]" for _, r in ordered.iterrows()]

    fig = go.Figure(
        data=[
            go.Bar(
                x=ordered[metric],
                y=labels,
                orientation="h",
                text=ordered[metric].round(1),
                textposition="auto",
                marker_color="#1f77b4",
            )
        ]
    )
    fig.update_layout(
        title=f"Multi-Basin Comparison: {metric_labels.get(metric, metric)}<br><sup>{EPISTEMIC_SUBTITLE}</sup>",
        xaxis_title=metric_labels.get(metric, metric),
        template="plotly_white",
    )
    return fig


def get_cyclone_track_map(
    steps_df: pd.DataFrame,
    tracks_gdf: gpd.GeoDataFrame,
    sids: Iterable[str] | None = None,
) -> folium.Map:
    """Build an interactive Folium trajectory map with intensity-colored synoptic point popups."""
    sub_steps = steps_df.copy()
    sub_tracks = tracks_gdf.copy()
    if sids is not None:
        sid_list = list(sids)
        if sid_list:
            sub_steps = sub_steps[sub_steps["sid"].isin(sid_list)]
            sub_tracks = sub_tracks[sub_tracks["sid"].isin(sid_list)]

    center_lat = float(sub_steps["lat"].mean()) if not sub_steps.empty else 18.0
    center_lon = float(sub_steps["lon"].mean()) if not sub_steps.empty else 85.0

    m = folium.Map(location=[center_lat, center_lon], zoom_start=4, tiles="OpenStreetMap")

    if not sub_tracks.empty:
        folium.GeoJson(
            sub_tracks.__geo_interface__,
            name="Storm Trajectories",
            style_function=lambda _: {"color": "#08306b", "weight": 2.5, "opacity": 0.85},
        ).add_to(m)

    for _, row in sub_steps.iterrows():
        color = _wind_to_color(row.get("wind_kt_1min_eq"))
        popup = (
            f"<b>{row['name']} ({int(row['season'])})</b><br>"
            f"Basin: {row['basin']} | Time: {row['iso_time']}<br>"
            f"Wind (1-min eq.): {row['wind_kt_1min_eq']} kt<br>"
            f"Pressure: {row['pressure_hpa']} hPa<br>"
            f"Speed: {row['translational_speed_kmh']} km/h<br>"
            f"<i>Historical Observation (NOAA IBTrACS)</i>"
        )
        folium.CircleMarker(
            location=[float(row["lat"]), float(row["lon"])],
            radius=4,
            color=color,
            fill=True,
            fill_color=color,
            fill_opacity=0.85,
            popup=folium.Popup(popup, max_width=260),
        ).add_to(m)

    folium.LayerControl().add_to(m)
    return m
