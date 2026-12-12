"""
app.py — Chakravyu Main Entry Point & Overview Dashboard

Project: Chakravyu (HackOdisha, NIT Rourkela)
"""

from __future__ import annotations

import sys
from pathlib import Path

import streamlit as st
from streamlit_folium import st_folium

PROJECT_ROOT = Path(__file__).resolve().parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from src.modules.spatial_exposure import TIER_HIGH, create_exposure_map, generate_track_buffers
from src.ui.components import (
    inject_styles,
    load_csv_safe,
    load_geojson_safe,
    render_epistemic_banner,
    render_hero,
    render_kpi_card,
)

st.set_page_config(
    page_title="Chakravyu — Disaster & Grid Resilience",
    page_icon="🌀",
    layout="wide",
)

inject_styles()
render_hero(
    "🌀 Chakravyu — Odisha Disaster & Grid Resilience Platform",
    "HackOdisha (NIT Rourkela) | Integrated Cyclone Analytics, Rainfall Intelligence, Geospatial Exposure & Cascade Simulation",
)

render_epistemic_banner(
    "Scientific Guardrail (Overview)",
    "Historical weather observations (NOAA IBTrACS, Open-Meteo ERA5), spatial proximity exposure (25/50/100 km buffers), "
    "and hypothetical cascade simulations are strictly separated. Geographic proximity does NOT equal physical destruction.",
    level="warning",
)

assets_df = load_csv_safe("infrastructure_assets.csv")
edges_df = load_csv_safe("dependency_edges.csv")
storms_df = load_csv_safe("cyclone_events_summary.csv", preserve_na_basin=True)
rain_summary_df = load_csv_safe("district_rainfall_summary.csv")
exposure_gdf = load_geojson_safe("infrastructure_exposure.geojson")
tracks_gdf = load_geojson_safe("cyclone_tracks_clean.geojson")

c1, c2, c3, c4 = st.columns(4)
with c1:
    render_kpi_card(
        "Curated Storms",
        f"{len(storms_df)} Storms" if not storms_df.empty else "0",
        "3 Ocean Basins (NI, SI, NA)",
    )
with c2:
    render_kpi_card(
        "Odisha Assets Mapped",
        f"{len(assets_df):,}" if not assets_df.empty else "0",
        "8 Coastal Districts | 7 Sectors",
    )
with c3:
    render_kpi_card(
        "Dependency Edges",
        f"{len(edges_df):,}" if not edges_df.empty else "0",
        "Modeled Functional Links",
    )
with c4:
    peak_rain = f"{rain_summary_df['max_mm'].max():.1f} mm" if not rain_summary_df.empty else "N/A"
    render_kpi_card(
        "Peak Daily Rainfall",
        peak_rain,
        "2018–2024 Coastal Archive",
    )

st.markdown("---")

left, right = st.columns([1.4, 1])
with left:
    st.subheader("🗺️ Odisha Coastal Multi-Layer Exposure Preview")
    if not exposure_gdf.empty and not tracks_gdf.empty:
        regional_tracks = tracks_gdf[tracks_gdf["basin"] == "NI"]
        buffers_gdf = generate_track_buffers(regional_tracks)
        high_exp = exposure_gdf[exposure_gdf["exposure_tier"] == TIER_HIGH]
        preview_map = create_exposure_map(high_exp, regional_tracks, buffers_gdf, max_points=350)
        st_folium(preview_map, width=None, height=430, returned_objects=[])
    else:
        st.info("Processed geospatial layers not found in `data/processed/`.")

with right:
    st.subheader("🧭 Platform Navigation & Architecture")
    st.markdown(
        """
        Use the left sidebar to explore all analytical modules:
        1. **Rainfall Intelligence:** 2018–2024 daily precipitation, Z-score (`Z > 2.0`), IQR, `IsolationForest` anomalies, and `±72h` cyclone rainfall spikes.
        2. **Cyclone & Hurricane Explorer:** NOAA IBTrACS v04r01 trajectories, Haversine kinematics, central pressure lifecycles, and cross-basin comparisons.
        3. **Infrastructure Explorer:** Filterable map of 5,001 Odisha assets, 25/50/100 km storm proximity buffers, and modeled dependency edges.
        4. **Cascade Simulator:** Interactive `NetworkX` BFS disruption propagation from hypothetical seed nodes with side-by-side scenario diffs.
        5. **Methodology & Limitations:** Full epistemic classifications, data provenance, and engineering assumptions.
        """
    )
    if not storms_df.empty:
        st.markdown("**High-Proximity Assets by Category (≤25 km):**")
        if not exposure_gdf.empty:
            hi_counts = (
                exposure_gdf[exposure_gdf["exposure_tier"] == TIER_HIGH]["category"]
                .value_counts()
                .rename_axis("Category")
                .reset_index(name="Assets ≤25 km")
            )
            st.dataframe(hi_counts, use_container_width=True, hide_index=True)
