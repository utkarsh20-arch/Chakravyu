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
