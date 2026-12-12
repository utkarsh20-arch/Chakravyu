"""
02_Cyclone_Hurricane_Explorer.py — Multi-Basin Cyclone & Hurricane Explorer Page
"""

from __future__ import annotations

import sys
from pathlib import Path

import streamlit as st
from streamlit_folium import st_folium

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from src.modules.cyclone_api import (
    compute_storm_district_proximity,
    get_cyclone_track_map,
    get_multi_basin_comparison_fig,
    get_wind_pressure_lifecycle_fig,
)
from src.ui.components import (
    inject_styles,
    load_csv_safe,
    load_geojson_safe,
    render_epistemic_banner,
    render_hero,
    render_kpi_card,
)

st.set_page_config(page_title="Cyclone & Hurricane Explorer | Chakravyu", page_icon="🌪️", layout="wide")
inject_styles()
render_hero(
    "🌪️ Global Cyclone & Hurricane Explorer (NOAA IBTrACS)",
    "Multi-Basin Best-Track Trajectories, Haversine Kinematics, Central Pressure Lifecycles & Odisha Proximity",
)

render_epistemic_banner(
    "Historical Observation (NOAA IBTrACS v04r01)",
    "All storm tracks, central pressures, and wind speeds are historical reanalysis records. Cross-basin comparisons are strictly "
    "meteorological; wind speeds include 1-min sustained equivalents alongside averaging-invariant central pressure (hPa).",
)

summary_df = load_csv_safe("cyclone_events_summary.csv", preserve_na_basin=True)
steps_df = load_csv_safe("cyclone_track_steps.csv", preserve_na_basin=True)
tracks_gdf = load_geojson_safe("cyclone_tracks_clean.geojson")
districts_gdf = load_geojson_safe("odisha_coastal_districts.geojson")

if summary_df.empty or steps_df.empty or tracks_gdf.empty:
    st.warning("Processed cyclone datasets not found in `data/processed/`.")
    st.stop()

with st.sidebar:
    st.header("🌀 Storm Selection")
    storm_options = {
        f"{r['name']} ({int(r['season'])}) — {r['cohort_group']}": r["sid"]
        for _, r in summary_df.iterrows()
    }
    default_labels = [k for k in storm_options if "FANI" in k or "AMPHAN" in k or "IAN" in k]
    selected_labels = st.multiselect(
        "Compare Storms Across Basins",
        options=list(storm_options.keys()),
        default=default_labels or list(storm_options.keys())[:2],
    )
    selected_sids = [storm_options[lbl] for lbl in selected_labels]

    metric_choice = st.selectbox(
        "Comparison Bar Metric",
        options=[
            "peak_wind_1min_eq_kt",
            "min_pressure_hpa",
            "total_track_length_km",
            "duration_hours",
            "avg_speed_kmh",
        ],
    )

sub_summary = summary_df[summary_df["sid"].isin(selected_sids)] if selected_sids else summary_df
c1, c2, c3, c4 = st.columns(4)
with c1:
    render_kpi_card("Selected Storms", f"{len(sub_summary)}", "Curated IBTrACS Cohort")
with c2:
    render_kpi_card("Peak Wind (1-min eq.)", f"{sub_summary['peak_wind_1min_eq_kt'].max():.0f} kt", "Max Sustained")
with c3:
    render_kpi_card("Lowest Pressure", f"{sub_summary['min_pressure_hpa'].min():.0f} hPa", "Deepest Core")
with c4:
    render_kpi_card("Longest Track", f"{sub_summary['total_track_length_km'].max():,.0f} km", "Haversine Path")

st.markdown("")
map_col, chart_col = st.columns([1.15, 1])
with map_col:
    st.subheader("🗺️ Interactive Synoptic Trajectory Map")
    track_map = get_cyclone_track_map(steps_df, tracks_gdf, sids=selected_sids or None)
    st_folium(track_map, width=None, height=430, returned_objects=[])
with chart_col:
    st.subheader("📈 Pressure & Wind Lifecycle Around Peak")
    st.plotly_chart(get_wind_pressure_lifecycle_fig(steps_df, sids=selected_sids or None), use_container_width=True)

st.plotly_chart(get_multi_basin_comparison_fig(sub_summary, metric=metric_choice), use_container_width=True)

st.subheader("📋 Storm Kinematic & Intensity Summary")
st.dataframe(sub_summary, use_container_width=True, hide_index=True)

if not districts_gdf.empty:
    st.subheader("📍 North Indian Ocean Storm-to-District Centroid Proximity (km)")
    prox_df = compute_storm_district_proximity(steps_df, districts_gdf, basin_filter="NI")
    st.dataframe(prox_df, use_container_width=True, hide_index=True)
