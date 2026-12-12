"""
03_Infrastructure_Explorer.py — Odisha Geospatial Infrastructure Exposure Page
"""

from __future__ import annotations

import sys
from pathlib import Path

import streamlit as st
from streamlit_folium import st_folium

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from src.modules.spatial_exposure import create_exposure_map, generate_track_buffers
from src.ui.components import (
    inject_styles,
    load_csv_safe,
    load_geojson_safe,
    render_epistemic_banner,
    render_hero,
    render_kpi_card,
)

st.set_page_config(page_title="Infrastructure Explorer | Chakravyu", page_icon="🏥", layout="wide")
inject_styles()
render_hero(
    "🏥 Odisha Coastal Infrastructure Exposure Explorer",
    "5,001 Validated Civil Assets, 25/50/100 km Storm Proximity Buffers & Assumed Functional Dependencies",
)

render_epistemic_banner(
    "Spatial Proximity / Exposure",
    "Assets within 25 km or 50 km buffers indicate geographic proximity to historical cyclone tracks — NEVER verified physical destruction.",
    level="warning",
)

exposure_gdf = load_geojson_safe("infrastructure_exposure.geojson")
tracks_gdf = load_geojson_safe("cyclone_tracks_clean.geojson")
edges_df = load_csv_safe("dependency_edges.csv")

if exposure_gdf.empty:
    st.warning("Processed infrastructure exposure GeoJSON not found in `data/processed/`.")
    st.stop()

with st.sidebar:
    st.header("🏗️ Infrastructure Filters")
    districts = sorted(exposure_gdf["district"].dropna().unique().tolist())
    sel_districts = st.multiselect("Coastal Districts", districts, default=districts)

    categories = sorted(exposure_gdf["category"].dropna().unique().tolist())
    default_cats = [c for c in categories if c != "Major Roads"]
    sel_categories = st.multiselect("Asset Categories", categories, default=default_cats or categories)

    tiers = sorted(exposure_gdf["exposure_tier"].dropna().unique().tolist())
    sel_tiers = st.multiselect("Proximity Exposure Tiers", tiers, default=tiers)

    search_query = st.text_input("Search Asset Name or ID", value="").strip().lower()

filtered = exposure_gdf[
    exposure_gdf["district"].isin(sel_districts)
    & exposure_gdf["category"].isin(sel_categories)
    & exposure_gdf["exposure_tier"].isin(sel_tiers)
].copy()

if search_query:
    mask = (
        filtered["asset_name"].astype(str).str.lower().str.contains(search_query, na=False)
        | filtered["asset_id"].astype(str).str.lower().str.contains(search_query, na=False)
    )
    filtered = filtered[mask]

c1, c2, c3, c4 = st.columns(4)
with c1:
    render_kpi_card("Filtered Assets", f"{len(filtered):,}", "Selected Scope")
with c2:
    hi_cnt = int((filtered["exposure_tier"] == "High Proximity (≤25 km)").sum())
    render_kpi_card("High Proximity (≤25 km)", f"{hi_cnt:,}", "Closest Corridor")
with c3:
    med_cnt = int((filtered["exposure_tier"] == "Moderate (25–50 km)").sum())
    render_kpi_card("Moderate (25–50 km)", f"{med_cnt:,}", "Secondary Buffer")
with c4:
    render_kpi_card("Modeled Edges", f"{len(edges_df):,}", "Assumed Dependencies")

st.markdown("")
if filtered.empty:
    st.info("No infrastructure assets match the selected filters. Try widening the district or category selection.")
else:
    regional_tracks = tracks_gdf[tracks_gdf["basin"] == "NI"] if not tracks_gdf.empty else tracks_gdf
    buffers_gdf = generate_track_buffers(regional_tracks) if not regional_tracks.empty else regional_tracks
    fmap = create_exposure_map(filtered, regional_tracks, buffers_gdf, max_points=800)
    st_folium(fmap, width=None, height=450, returned_objects=[])

    display_cols = [
        "asset_id",
        "asset_name",
        "category",
        "district",
        "capacity_tier",
        "min_track_distance_km",
        "exposure_tier",
        "nearest_storm_name",
    ]
    avail_cols = [c for c in display_cols if c in filtered.columns]
    st.subheader("📋 Filtered Infrastructure Inventory")
    st.dataframe(filtered[avail_cols].head(300), use_container_width=True, hide_index=True)

if not edges_df.empty:
    st.subheader("🔗 Modeled Functional Dependency Edges (Sample / Filtered)")
    if not filtered.empty:
        ids = set(filtered["asset_id"].astype(str))
        rel_edges = edges_df[edges_df["source_id"].isin(ids) | edges_df["target_id"].isin(ids)]
    else:
        rel_edges = edges_df
    st.dataframe(rel_edges.head(200), use_container_width=True, hide_index=True)
