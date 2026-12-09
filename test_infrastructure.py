"""
test_infrastructure.py — Automated Pytest Verification for Module 1 (Utkarsh)

Verifies Phase 1.1 deliverables:
- Zero null coordinates or empty geometries
- Valid EPSG:4326 CRS and Odisha geographic bounds
- Unique asset_id strings and exact schema columns
- Non-empty counts across all 7 critical infrastructure categories
- Canonical district name enforcement
- Synthetic pipeline test for polyline centroid extraction and invalid geometry handling
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import geopandas as gpd
import pandas as pd
import pytest

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from src.modules.infra_cleaner import (
    CATEGORY_FILES,
    OUTPUT_COLUMNS,
    STUDY_DISTRICTS,
    clean_infrastructure_datasets,
)

PROCESSED_DIR = PROJECT_ROOT / "data" / "processed"
ASSETS_CSV = PROCESSED_DIR / "infrastructure_assets.csv"
ASSETS_GEOJSON = PROCESSED_DIR / "infrastructure_assets.geojson"
DISTRICTS_GEOJSON = PROCESSED_DIR / "odisha_coastal_districts.geojson"

EXPECTED_CATEGORIES = {cat for cat, _ in CATEGORY_FILES.values()}


def test_processed_deliverables_exist():
    assert ASSETS_CSV.exists(), "Missing data/processed/infrastructure_assets.csv"
    assert ASSETS_GEOJSON.exists(), "Missing data/processed/infrastructure_assets.geojson"
    assert DISTRICTS_GEOJSON.exists(), "Missing data/processed/odisha_coastal_districts.geojson"


def test_csv_schema_and_zero_null_coordinates():
    df = pd.read_csv(ASSETS_CSV)
    assert list(df.columns) == OUTPUT_COLUMNS
    assert len(df) > 0
    assert df["latitude"].isna().sum() == 0
    assert df["longitude"].isna().sum() == 0
    assert df["asset_id"].isna().sum() == 0
    assert df["asset_name"].isna().sum() == 0


def test_unique_asset_ids_and_non_empty_categories():
    df = pd.read_csv(ASSETS_CSV)
    assert df["asset_id"].is_unique
    assert df["asset_id"].astype(str).str.len().gt(0).all()

    counts = df["category"].value_counts().to_dict()
    for category in EXPECTED_CATEGORIES:
        assert counts.get(category, 0) > 0, f"Category '{category}' is empty"


def test_valid_epsg4326_bounds_and_canonical_districts():
    gdf = gpd.read_file(ASSETS_GEOJSON)
    assert gdf.crs is not None
    assert gdf.crs.to_epsg() == 4326
    assert gdf.geometry.isna().sum() == 0
    assert (~gdf.geometry.is_empty).all()

    # Odisha coastal bounds sanity check (within valid WGS84 and regional box)
    assert gdf["latitude"].between(18.0, 23.0).all()
    assert gdf["longitude"].between(83.0, 88.0).all()

    assert set(gdf["district"].unique()).issubset(set(STUDY_DISTRICTS))


def test_synthetic_cleaner_handles_invalid_geom_and_polylines(tmp_path: Path):
    raw_dir = tmp_path / "raw"
    processed_dir = tmp_path / "processed"
    raw_dir.mkdir()

    # Create a minimal canonical district polygon (Puri box)
    districts = {
        "type": "FeatureCollection",
        "features": [
            {
                "type": "Feature",
                "properties": {"name": "Puri"},
                "geometry": {
                    "type": "Polygon",
                    "coordinates": [[[85.0, 19.5], [86.0, 19.5], [86.0, 20.5], [85.0, 20.5], [85.0, 19.5]]],
                },
            }
        ],
    }
    (raw_dir / "odisha_districts.geojson").write_text(json.dumps(districts), encoding="utf-8")

    # Hospitals: 1 valid point inside Puri, 1 outside, 1 null geometry
    hospitals = {
        "type": "FeatureCollection",
        "features": [
            {
                "type": "Feature",
                "id": "node/1",
                "properties": {"name": "Puri District Hospital", "emergency": "yes"},
                "geometry": {"type": "Point", "coordinates": [85.83, 19.81]},
            },
            {
                "type": "Feature",
                "id": "node/2",
                "properties": {"name": "Outside Hospital"},
                "geometry": {"type": "Point", "coordinates": [80.0, 15.0]},
            },
            {
                "type": "Feature",
                "id": "node/3",
                "properties": {"name": "Null Hospital"},
                "geometry": None,
            },
        ],
    }
    (raw_dir / "osm_hospitals.geojson").write_text(json.dumps(hospitals), encoding="utf-8")

    # Roads: 1 LineString inside Puri
    roads = {
        "type": "FeatureCollection",
        "features": [
            {
                "type": "Feature",
                "id": "way/10",
                "properties": {"name": "NH-316", "highway": "trunk"},
                "geometry": {"type": "LineString", "coordinates": [[85.80, 19.80], [85.84, 19.84]]},
            }
        ],
    }
    (raw_dir / "osm_roads.geojson").write_text(json.dumps(roads), encoding="utf-8")

    # Water: 1 malformed polygon (only 2 coords) + 1 valid point
    water = {
        "type": "FeatureCollection",
        "features": [
            {
                "type": "Feature",
                "id": "way/99",
                "properties": {"name": "Broken Water Polygon"},
                "geometry": {"type": "Polygon", "coordinates": [[[85.8, 19.8], [85.9, 19.9]]]},
            },
            {
                "type": "Feature",
                "id": "node/100",
                "properties": {"name": "Puri Water Works"},
                "geometry": {"type": "Point", "coordinates": [85.82, 19.82]},
            },
        ],
    }
    (raw_dir / "osm_water.geojson").write_text(json.dumps(water), encoding="utf-8")

    assets_gdf, districts_gdf = clean_infrastructure_datasets(raw_dir=raw_dir, processed_dir=processed_dir)
    assert len(districts_gdf) == 1
    assert len(assets_gdf) == 3  # 1 hospital, 1 road, 1 water plant
    assert set(assets_gdf["district"]) == {"Puri"}

    road_row = assets_gdf[assets_gdf["category"] == "Major Roads"].iloc[0]
    assert road_row.geometry.geom_type == "LineString"
    assert road_row["capacity_tier"] == "High"
    assert 19.80 < road_row["latitude"] < 19.84


# ---------------------------------------------------------------------------
# Phase 1.2: Geospatial Exposure & Distance Analysis Tests
# ---------------------------------------------------------------------------

def test_exposure_tier_classification():
    from src.modules.spatial_exposure import (
        TIER_HIGH,
        TIER_LOW,
        TIER_MODERATE,
        TIER_OUTSIDE,
        classify_exposure_tier,
    )

    assert classify_exposure_tier(0.0) == TIER_HIGH
    assert classify_exposure_tier(25.0) == TIER_HIGH
    assert classify_exposure_tier(25.1) == TIER_MODERATE
    assert classify_exposure_tier(50.0) == TIER_MODERATE
    assert classify_exposure_tier(75.0) == TIER_LOW
    assert classify_exposure_tier(100.0) == TIER_LOW
    assert classify_exposure_tier(100.5) == TIER_OUTSIDE


def test_known_coordinate_distance_and_buffer_containment():
    from shapely.geometry import LineString, Point
    from src.modules.spatial_exposure import (
        EPISTEMIC_LABEL,
        TIER_HIGH,
        TIER_OUTSIDE,
        compute_track_exposure,
        generate_track_buffers,
    )

    # Track along ~20.0 N latitude from 85.0 E to 86.0 E
    tracks = gpd.GeoDataFrame(
        [{"sid": "TEST_STORM", "name": "Test Cyclone", "geometry": LineString([(85.0, 20.0), (86.0, 20.0)])}],
        geometry="geometry",
        crs="EPSG:4326",
    )
    # 0.1 deg lat ~ 11.1 km (<= 25 km), 1.5 deg lat ~ 166 km (> 100 km)
    assets = gpd.GeoDataFrame(
        [
            {"asset_id": "A1", "asset_name": "Near Hospital", "category": "Hospitals/Healthcare", "geometry": Point(85.5, 20.1)},
            {"asset_id": "A2", "asset_name": "Far Substation", "category": "Power Substations/Grids", "geometry": Point(85.5, 21.5)},
        ],
        geometry="geometry",
        crs="EPSG:4326",
    )

    exp = compute_track_exposure(assets, tracks)
    near_dist = exp.loc[exp["asset_id"] == "A1", "min_track_distance_km"].iloc[0]
    far_dist = exp.loc[exp["asset_id"] == "A2", "min_track_distance_km"].iloc[0]

    assert 10.5 <= near_dist <= 11.8
    assert 160.0 <= far_dist <= 170.0
    assert exp.loc[exp["asset_id"] == "A1", "exposure_tier"].iloc[0] == TIER_HIGH
    assert exp.loc[exp["asset_id"] == "A2", "exposure_tier"].iloc[0] == TIER_OUTSIDE
    assert (exp["epistemic_label"] == EPISTEMIC_LABEL).all()

    buffers = generate_track_buffers(tracks, radii_km=(25, 50, 100))
    buf_25 = buffers[buffers["buffer_km"] == 25].geometry.iloc[0]
    assert buf_25.contains(Point(85.5, 20.1))
    assert not buf_25.contains(Point(85.5, 21.5))


def test_spatial_exposure_pipeline_with_rainfall_join(tmp_path: Path):
    from shapely.geometry import LineString, Point, Polygon
    from src.modules.spatial_exposure import create_exposure_map, generate_track_buffers, run_spatial_exposure

    proc = tmp_path / "processed"
    docs = tmp_path / "docs"
    proc.mkdir()

    districts = gpd.GeoDataFrame(
        [{"district": "Puri", "geometry": Polygon([(85.0, 19.5), (86.0, 19.5), (86.0, 20.5), (85.0, 20.5)])}],
        geometry="geometry",
        crs="EPSG:4326",
    )
    districts.to_file(proc / "odisha_coastal_districts.geojson", driver="GeoJSON")

    assets = gpd.GeoDataFrame(
        [
            {
                "asset_id": "HOSP_0001",
                "asset_name": "Puri Hospital",
                "category": "Hospitals/Healthcare",
                "district": "Puri",
                "latitude": 19.8,
                "longitude": 85.8,
                "capacity_tier": "High",
                "data_source": "Test",
                "geometry": Point(85.8, 19.8),
            }
        ],
        geometry="geometry",
        crs="EPSG:4326",
    )
    assets.to_file(proc / "infrastructure_assets.geojson", driver="GeoJSON")

    tracks = gpd.GeoDataFrame(
        [{"sid": "FANI_2019", "name": "Fani", "geometry": LineString([(85.5, 19.5), (85.9, 20.2)])}],
        geometry="geometry",
        crs="EPSG:4326",
    )
    tracks.to_file(proc / "cyclone_tracks_clean.geojson", driver="GeoJSON")

    rain = pd.DataFrame([{"district": "Puri", "rainfall_anomaly_flag": "Extreme (Z > 2.0)"}])
    rain.to_csv(proc / "district_rainfall_summary.csv", index=False)

    exp_gdf, summary_df = run_spatial_exposure(processed_dir=proc, docs_dir=docs, save_map=True)
    assert (proc / "infrastructure_exposure.geojson").exists()
    assert (proc / "infrastructure_exposure_summary.csv").exists()
    assert (docs / "exposure_verification_map.html").exists()
    assert exp_gdf["rainfall_anomaly_flag"].iloc[0] == "Extreme (Z > 2.0)"
    assert summary_df["asset_count"].sum() == 1

    fmap = create_exposure_map(exp_gdf, tracks, generate_track_buffers(tracks))
    assert fmap is not None



# ---------------------------------------------------------------------------
# Phase 1.3: Infrastructure Dependency Graph Dataset Tests
# ---------------------------------------------------------------------------

def test_dependency_edges_referential_integrity_and_no_self_loops():
    from src.modules.dependency_builder import EDGE_COLUMNS

    edges_csv = PROCESSED_DIR / "dependency_edges.csv"
    assert edges_csv.exists(), "Missing data/processed/dependency_edges.csv"

    assets_df = pd.read_csv(ASSETS_CSV)
    edges_df = pd.read_csv(edges_csv)

    assert list(edges_df.columns) == EDGE_COLUMNS
    assert len(edges_df) > 0
    assert edges_df["edge_id"].is_unique

    valid_ids = set(assets_df["asset_id"].astype(str))
    assert set(edges_df["source_id"].astype(str)).issubset(valid_ids)
    assert set(edges_df["target_id"].astype(str)).issubset(valid_ids)

    # Zero self-loops
    assert (edges_df["source_id"] != edges_df["target_id"]).all()

    # Valid dependency types, distances, and weights
    assert set(edges_df["dependency_type"].unique()).issubset(
        {"power_supply", "water_supply", "telecom_backhaul", "transport_access"}
    )
    assert (edges_df["distance_km"] >= 0).all()
    assert edges_df["criticality_weight"].between(0.0, 1.0, inclusive="right").all()


def test_synthetic_dependency_builder_respects_radius_cutoff():
    from shapely.geometry import Point
    from src.modules.dependency_builder import build_dependency_edges

    # Substation at (85.80, 19.80); Hospital 1 ~2 km away, Hospital 2 ~55 km away (> 15 km cutoff)
    assets = gpd.GeoDataFrame(
        [
            {"asset_id": "POWR_0001", "asset_name": "Substation S1", "category": "Power Substations/Grids", "geometry": Point(85.80, 19.80)},
            {"asset_id": "HOSP_0001", "asset_name": "Near Hospital", "category": "Hospitals/Healthcare", "geometry": Point(85.81, 19.81)},
            {"asset_id": "HOSP_0002", "asset_name": "Far Hospital", "category": "Hospitals/Healthcare", "geometry": Point(85.80, 20.30)},
        ],
        geometry="geometry",
        crs="EPSG:4326",
    )

    edges = build_dependency_edges(assets)
    assert len(edges) == 1
    assert edges.loc[0, "source_id"] == "POWR_0001"
    assert edges.loc[0, "target_id"] == "HOSP_0001"
    assert edges.loc[0, "dependency_type"] == "power_supply"
    assert edges.loc[0, "distance_km"] < 15.0

