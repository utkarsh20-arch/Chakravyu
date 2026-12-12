"""
spatial_exposure.py — Phase 1.2: Geospatial Exposure & Distance Analysis

Module Owner: Utkarsh (Module 1: Infrastructure Intelligence & Geospatial Exposure)
Project: Chakravyu (HackOdisha, NIT Rourkela)

Computes minimum metric spatial distance (UTM Zone 45N / EPSG:32645) from every
cleaned Odisha infrastructure asset to historical cyclone track LineStrings,
generates multi-ring proximity buffers (25 km, 50 km, 100 km), assigns categorical
exposure tiers, spatially joins district-level rainfall anomaly flags, and builds
an interactive Folium verification map.

Epistemic Guardrail:
    All outputs represent "Spatial Proximity / Exposure" only. Geographic
    proximity to a storm track or extreme-rainfall district NEVER implies
    verified physical destruction or operational failure.
"""

from __future__ import annotations

import logging
from pathlib import Path
from typing import Iterable

import folium
import geopandas as gpd
import pandas as pd
from shapely.geometry import LineString

logger = logging.getLogger(__name__)

PROJECT_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_PROCESSED_DIR = PROJECT_ROOT / "data" / "processed"
DEFAULT_DOCS_DIR = PROJECT_ROOT / "docs"

WGS84_CRS = "EPSG:4326"
METRIC_CRS = "EPSG:32645"  # UTM Zone 45N (Odisha)

BUFFER_RADII_KM: tuple[int, ...] = (25, 50, 100)

TIER_HIGH = "High Proximity (≤25 km)"
TIER_MODERATE = "Moderate (25–50 km)"
TIER_LOW = "Low (50–100 km)"
TIER_OUTSIDE = "Outside (>100 km)"

EPISTEMIC_LABEL = "Spatial Proximity / Exposure"


def classify_exposure_tier(distance_km: float) -> str:
    """Assign categorical exposure tier based on distance (km) to storm track."""
    if distance_km <= 25.0:
        return TIER_HIGH
    if distance_km <= 50.0:
        return TIER_MODERATE
    if distance_km <= 100.0:
        return TIER_LOW
    return TIER_OUTSIDE


def build_tracks_from_points(
    track_points_df: pd.DataFrame,
    sid_col: str = "sid",
    lat_col: str = "lat",
    lon_col: str = "lon",
    time_col: str = "iso_time",
) -> gpd.GeoDataFrame:
    """Construct chronological LineString storm trajectories from point observations."""
    rows: list[dict] = []
    for sid, group in track_points_df.groupby(sid_col):
        ordered = group.sort_values(time_col) if time_col in group.columns else group
        coords = list(zip(ordered[lon_col].astype(float), ordered[lat_col].astype(float)))
        if len(coords) < 2:
            continue
        storm_name = str(ordered["name"].iloc[0]) if "name" in ordered.columns else str(sid)
        rows.append({"sid": str(sid), "name": storm_name, "geometry": LineString(coords)})

    if not rows:
        return gpd.GeoDataFrame(columns=["sid", "name", "geometry"], geometry="geometry", crs=WGS84_CRS)
    return gpd.GeoDataFrame(rows, geometry="geometry", crs=WGS84_CRS)


def load_or_build_sample_tracks(tracks_path: Path) -> tuple[gpd.GeoDataFrame, bool]:
    """
    Load Sarthak's cleaned cyclone tracks GeoJSON if available; otherwise return
    an illustrative Odisha coastal sample track for standalone Phase 1.2 verification.
    """
    if tracks_path.exists():
        gdf = gpd.read_file(tracks_path)
        if gdf.crs is None:
            gdf = gdf.set_crs(WGS84_CRS)
        return gdf.to_crs(WGS84_CRS), False

    logger.warning(
        "Cyclone tracks file %s not found; using illustrative Odisha coastal track "
        "until Sarthak's IBTrACS handoff is placed in data/processed/.",
        tracks_path,
    )
    sample_track = LineString(
        [
            (85.45, 19.35),  # Offshore Puri
            (85.82, 19.80),  # Puri coast landfall corridor
            (85.86, 20.27),  # Khordha / Bhubaneswar corridor
            (86.10, 20.52),  # Cuttack / Jagatsinghpur corridor
            (86.52, 20.95),  # Bhadrak / Kendrapara corridor
            (86.93, 21.49),  # Balasore corridor
        ]
    )
    gdf = gpd.GeoDataFrame(
        [
            {
                "sid": "ILLUSTRATIVE_ODISHA_TRACK",
                "name": "Illustrative Coastal Track (Placeholder)",
                "geometry": sample_track,
            }
        ],
        geometry="geometry",
        crs=WGS84_CRS,
    )
    return gdf, True


def generate_track_buffers(
    tracks_gdf: gpd.GeoDataFrame,
    radii_km: Iterable[int] = BUFFER_RADII_KM,
) -> gpd.GeoDataFrame:
    """Generate dissolved multi-ring proximity buffer polygons in WGS84."""
    if tracks_gdf.empty:
        return gpd.GeoDataFrame(
            columns=["buffer_km", "exposure_tier", "geometry"],
            geometry="geometry",
            crs=WGS84_CRS,
        )

    tracks_metric = tracks_gdf.to_crs(METRIC_CRS)
    unified_track = tracks_metric.geometry.union_all()

    records = []
    for radius_km in sorted(radii_km):
        buf_geom = unified_track.buffer(radius_km * 1000.0)
        records.append(
            {
                "buffer_km": int(radius_km),
                "exposure_tier": classify_exposure_tier(float(radius_km)),
                "geometry": buf_geom,
            }
        )

    buffers_metric = gpd.GeoDataFrame(records, geometry="geometry", crs=METRIC_CRS)
    return buffers_metric.to_crs(WGS84_CRS)


def compute_track_exposure(
    assets_gdf: gpd.GeoDataFrame,
    tracks_gdf: gpd.GeoDataFrame,
) -> gpd.GeoDataFrame:
    """Compute exact minimum Euclidean distance (km) in EPSG:32645 from assets to tracks."""
    result = assets_gdf.copy()
    if result.crs is None:
        result = result.set_crs(WGS84_CRS)

    if tracks_gdf.empty:
        result["min_track_distance_km"] = pd.NA
        result["exposure_tier"] = TIER_OUTSIDE
        result["nearest_storm_name"] = "None"
        result["epistemic_label"] = EPISTEMIC_LABEL
        return result

    assets_metric = result.to_crs(METRIC_CRS)
    tracks_metric = tracks_gdf.to_crs(METRIC_CRS)

    name_col = "name" if "name" in tracks_metric.columns else "sid"
    distances_by_track: dict[str, pd.Series] = {}
    for idx, track_row in tracks_metric.iterrows():
        label = str(track_row.get(name_col) or f"Track_{idx}")
        distances_by_track[label] = assets_metric.geometry.distance(track_row.geometry) / 1000.0

    dist_df = pd.DataFrame(distances_by_track, index=result.index)
    min_dist = dist_df.min(axis=1).round(3)
    nearest_storm = dist_df.idxmin(axis=1)

    result["min_track_distance_km"] = min_dist
    result["exposure_tier"] = min_dist.apply(classify_exposure_tier)
    result["nearest_storm_name"] = nearest_storm
    result["epistemic_label"] = EPISTEMIC_LABEL
    return result


def join_district_rainfall(
    exposure_gdf: gpd.GeoDataFrame,
    districts_gdf: gpd.GeoDataFrame,
    rainfall_summary_path: Path | None = None,
) -> gpd.GeoDataFrame:
    """
    Spatially join assets to coastal district polygons enriched with Daksh's
    district rainfall anomaly classifications (when available).
    """
    districts_enriched = districts_gdf[["district", "geometry"]].copy()
    if districts_enriched.crs is None:
        districts_enriched = districts_enriched.set_crs(WGS84_CRS)
    districts_enriched = districts_enriched.to_crs(WGS84_CRS)

    if rainfall_summary_path is not None and rainfall_summary_path.exists():
        rain_df = pd.read_csv(rainfall_summary_path)
        rain_cols = [c for c in rain_df.columns if c != "district"]
        districts_enriched = districts_enriched.merge(rain_df, on="district", how="left")
        for col in rain_cols:
            if col in exposure_gdf.columns:
                exposure_gdf = exposure_gdf.drop(columns=[col])
        exposure_gdf["rainfall_data_status"] = "Joined (Daksh Summary)"
    else:
        districts_enriched["rainfall_anomaly_flag"] = "Pending Daksh Handoff"
        exposure_gdf["rainfall_data_status"] = "Pending Daksh Handoff"

    # Spatial join using representative centroids for deterministic 1-to-1 district match
    pts = exposure_gdf.copy()
    if "latitude" in pts.columns and "longitude" in pts.columns:
        pts_geom = gpd.points_from_xy(pts["longitude"], pts["latitude"], crs=WGS84_CRS)
        pts_for_join = gpd.GeoDataFrame(pts[["asset_id"]], geometry=pts_geom, crs=WGS84_CRS)
    else:
        pts_for_join = gpd.GeoDataFrame(pts[["asset_id"]], geometry=pts.geometry, crs=WGS84_CRS)

    joined = gpd.sjoin(pts_for_join, districts_enriched, how="left", predicate="within")
    joined = joined.drop(columns=[c for c in ("index_right", "geometry") if c in joined.columns])
    joined = joined.drop_duplicates(subset=["asset_id"])

    # Preserve original asset district if boundary edge causes point-in-polygon miss
    if "district" in joined.columns and "district" in exposure_gdf.columns:
        joined = joined.rename(columns={"district": "sjoin_district"})

    merged = exposure_gdf.merge(joined, on="asset_id", how="left")
    if "sjoin_district" in merged.columns:
        merged["district"] = merged["sjoin_district"].fillna(merged["district"])
        merged = merged.drop(columns=["sjoin_district"])

    return merged


def create_exposure_map(
    exposure_gdf: gpd.GeoDataFrame,
    tracks_gdf: gpd.GeoDataFrame,
    buffers_gdf: gpd.GeoDataFrame,
    output_html: Path | None = None,
    max_points: int = 1200,
) -> folium.Map:
    """Build an interactive Folium verification map with storm buffers and exposed assets."""
    center_lat = float(exposure_gdf["latitude"].mean()) if not exposure_gdf.empty else 20.25
    center_lon = float(exposure_gdf["longitude"].mean()) if not exposure_gdf.empty else 85.85

    m = folium.Map(location=[center_lat, center_lon], zoom_start=8, tiles="OpenStreetMap")

    buffer_colors = {25: "#d73027", 50: "#fc8d59", 100: "#fee08b"}
    for _, row in buffers_gdf.sort_values("buffer_km", ascending=False).iterrows():
        km = int(row["buffer_km"])
        color = buffer_colors.get(km, "#91bfdb")
        folium.GeoJson(
            row.geometry.__geo_interface__,
            name=f"{km} km Proximity Buffer",
            style_function=lambda _, c=color: {
                "fillColor": c,
                "color": c,
                "weight": 1.5,
                "fillOpacity": 0.12,
            },
        ).add_to(m)

    if not tracks_gdf.empty:
        folium.GeoJson(
            tracks_gdf.__geo_interface__,
            name="Cyclone Track",
            style_function=lambda _: {"color": "#08306b", "weight": 3},
        ).add_to(m)

    tier_colors = {
        TIER_HIGH: "#d73027",
        TIER_MODERATE: "#fc8d59",
        TIER_LOW: "#4575b4",
        TIER_OUTSIDE: "#636363",
    }

    # Prioritize critical point facilities and high-proximity assets if subsampling for browser speed
    plot_df = exposure_gdf[exposure_gdf["category"] != "Major Roads"].head(max_points)
    for _, row in plot_df.iterrows():
        color = tier_colors.get(row["exposure_tier"], "#636363")
        popup_text = (
            f"<b>{row['asset_name']}</b><br>"
            f"Category: {row['category']}<br>"
            f"District: {row['district']}<br>"
            f"Track Distance: {row['min_track_distance_km']} km<br>"
            f"Tier: {row['exposure_tier']}<br>"
            f"<i>{EPISTEMIC_LABEL} (Not physical damage)</i>"
        )
        folium.CircleMarker(
            location=[float(row["latitude"]), float(row["longitude"])],
            radius=4,
            color=color,
            fill=True,
            fill_color=color,
            fill_opacity=0.8,
            popup=folium.Popup(popup_text, max_width=280),
        ).add_to(m)

    folium.LayerControl().add_to(m)
    if output_html is not None:
        output_html.parent.mkdir(parents=True, exist_ok=True)
        m.save(str(output_html))
    return m


def run_spatial_exposure(
    processed_dir: Path = DEFAULT_PROCESSED_DIR,
    docs_dir: Path = DEFAULT_DOCS_DIR,
    save_map: bool = True,
) -> tuple[gpd.GeoDataFrame, pd.DataFrame]:
    """Execute Phase 1.2 spatial exposure pipeline and write GeoJSON + CSV outputs."""
    assets_gdf = gpd.read_file(processed_dir / "infrastructure_assets.geojson")
    districts_gdf = gpd.read_file(processed_dir / "odisha_coastal_districts.geojson")

    tracks_gdf, is_placeholder_track = load_or_build_sample_tracks(
        processed_dir / "cyclone_tracks_clean.geojson"
    )
    buffers_gdf = generate_track_buffers(tracks_gdf)
    exposure_gdf = compute_track_exposure(assets_gdf, tracks_gdf)
    exposure_gdf["track_data_status"] = (
        "Illustrative Placeholder (Pending Sarthak Handoff)"
        if is_placeholder_track
        else "Historical Observation (NOAA IBTrACS)"
    )

    exposure_gdf = join_district_rainfall(
        exposure_gdf,
        districts_gdf,
        rainfall_summary_path=processed_dir / "district_rainfall_summary.csv",
    )

    exposure_geojson = processed_dir / "infrastructure_exposure.geojson"
    exposure_summary_csv = processed_dir / "infrastructure_exposure_summary.csv"

    exposure_gdf.to_file(exposure_geojson, driver="GeoJSON")
    summary_cols = [c for c in exposure_gdf.columns if c != "geometry"]
    exposure_gdf[summary_cols].to_csv(exposure_summary_csv, index=False)

    if save_map:
        create_exposure_map(
            exposure_gdf,
            tracks_gdf,
            buffers_gdf,
            output_html=docs_dir / "exposure_verification_map.html",
        )

    summary_counts = (
        exposure_gdf.groupby(["category", "exposure_tier"], dropna=False)
        .size()
        .reset_index(name="asset_count")
    )
    return exposure_gdf, summary_counts


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(levelname)s: %(message)s")
    exposure, summary = run_spatial_exposure()
    print(f"Computed spatial exposure for {len(exposure)} assets.")
    print("\nExposure Tier Breakdown:")
    print(exposure["exposure_tier"].value_counts().to_string())
    print("\nCategory x Exposure Tier:")
    print(summary.to_string(index=False))
