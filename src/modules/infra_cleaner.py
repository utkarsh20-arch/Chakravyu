"""
infra_cleaner.py — Phase 1.1: Infrastructure Data Collection & Schema Normalization

Module Owner: Utkarsh (Module 1: Infrastructure Intelligence & Geospatial Exposure)
Project: Chakravyu (HackOdisha, NIT Rourkela)

Ingests raw OpenStreetMap GeoJSON extracts and Odisha administrative district boundaries,
cleans invalid/null geometries, filters to target coastal study districts using canonical
district keys, computes representative centroids for polyline/polygon assets in metric CRS
(EPSG:32645) while preserving full geometries in GeoJSON, and exports schema-validated
outputs to data/processed/.
"""

from __future__ import annotations

import json
import logging
from pathlib import Path
from typing import Any

import geopandas as gpd
import pandas as pd
from shapely.geometry import shape
from shapely.validation import make_valid

logger = logging.getLogger(__name__)

PROJECT_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_RAW_DIR = PROJECT_ROOT / "data" / "raw"
DEFAULT_PROCESSED_DIR = PROJECT_ROOT / "data" / "processed"

WGS84_CRS = "EPSG:4326"
METRIC_CRS = "EPSG:32645"  # UTM Zone 45N (Odisha)

CANONICAL_DISTRICT_MAP: dict[str, str] = {
    "Baleshwar": "Balasore",
    "Balasore": "Balasore",
    "Bhadrak": "Bhadrak",
    "Cuttack": "Cuttack",
    "Ganjam": "Ganjam",
    "Jagatsinghapur": "Jagatsinghpur",
    "Jagatsinghpur": "Jagatsinghpur",
    "Kendrapara": "Kendrapara",
    "Khordha": "Khordha",
    "Khurda": "Khordha",
    "Puri": "Puri",
}

STUDY_DISTRICTS: tuple[str, ...] = (
    "Balasore",
    "Bhadrak",
    "Cuttack",
    "Ganjam",
    "Jagatsinghpur",
    "Kendrapara",
    "Khordha",
    "Puri",
)

CATEGORY_FILES: dict[str, tuple[str, str]] = {
    "osm_hospitals.geojson": ("Hospitals/Healthcare", "HOSP"),
    "osm_substations.geojson": ("Power Substations/Grids", "POWR"),
    "osm_telecom.geojson": ("Telecom Towers", "TELE"),
    "osm_water.geojson": ("Water Supply Plants", "WATR"),
    "osm_shelters.geojson": ("Cyclone Shelters", "SHLT"),
    "osm_roads.geojson": ("Major Roads", "ROAD"),
    "osm_bridges.geojson": ("Bridges", "BRDG"),
}

OUTPUT_COLUMNS: list[str] = [
    "asset_id",
    "asset_name",
    "category",
    "district",
    "latitude",
    "longitude",
    "capacity_tier",
    "data_source",
]


def _safe_load_geojson(path: Path) -> gpd.GeoDataFrame:
    """Load a GeoJSON file while safely repairing or skipping malformed geometries."""
    with path.open("r", encoding="utf-8") as fh:
        raw_data: dict[str, Any] = json.load(fh)

    records: list[dict[str, Any]] = []
    skipped = 0
    for feat in raw_data.get("features", []):
        geom_dict = feat.get("geometry")
        if not geom_dict:
            skipped += 1
            continue
        try:
            geom = shape(geom_dict)
            if geom.is_empty:
                skipped += 1
                continue
            if not geom.is_valid:
                geom = make_valid(geom)
            if geom.is_empty:
                skipped += 1
                continue
        except Exception:
            skipped += 1
            continue

        props = dict(feat.get("properties") or {})
        props["osm_raw_id"] = props.get("@id") or props.get("id") or feat.get("id") or ""
        props["geometry"] = geom
        records.append(props)

    if skipped:
        logger.warning("Skipped %d invalid/empty geometries in %s", skipped, path.name)

    if not records:
        return gpd.GeoDataFrame(columns=["osm_raw_id", "geometry"], geometry="geometry", crs=WGS84_CRS)

    return gpd.GeoDataFrame(records, geometry="geometry", crs=WGS84_CRS)


def load_coastal_districts(
    districts_path: Path,
    study_districts: tuple[str, ...] = STUDY_DISTRICTS,
) -> gpd.GeoDataFrame:
    """Load Odisha district boundaries, drop label points, and standardize coastal district names."""
    gdf = _safe_load_geojson(districts_path)
    gdf = gdf[gdf.geometry.geom_type.isin(["Polygon", "MultiPolygon"])].copy()

    gdf["district"] = gdf["name"].map(CANONICAL_DISTRICT_MAP)
    gdf = gdf[gdf["district"].isin(study_districts)].copy()
    gdf = gdf[["district", "geometry"]].drop_duplicates(subset=["district"]).reset_index(drop=True)
    return gdf.to_crs(WGS84_CRS)


def _infer_capacity_tier(row: pd.Series, category: str) -> str:
    """Derive a deterministic criticality/capacity tier from available OSM attributes."""
    if category == "Major Roads":
        highway = str(row.get("highway", "")).lower()
        return "High" if highway == "trunk" else "Medium"
    if category == "Bridges":
        highway = str(row.get("highway", "")).lower()
        if highway == "trunk":
            return "High"
        return "Medium" if highway == "primary" else "Standard"
    if category == "Power Substations/Grids":
        voltage_raw = str(row.get("voltage", ""))
        digits = "".join(ch for ch in voltage_raw.split(";")[0] if ch.isdigit())
        if digits and int(digits) >= 132000:
            return "High"
        return "Medium" if row.get("substation") in ("transmission", "primary") else "Standard"
    if category == "Hospitals/Healthcare":
        if str(row.get("emergency", "")).lower() == "yes":
            return "High"
        return "Medium" if pd.notna(row.get("beds")) else "Standard"
    return "Standard"


def _extract_asset_name(row: pd.Series, category: str, idx: int) -> str:
    """Extract a clean human-readable asset name with deterministic fallback."""
    for col in ("name", "alt_name", "ref"):
        val = row.get(col)
        if pd.notna(val) and str(val).strip():
            return str(val).strip()
    short_label = category.split("/")[0].rstrip("s")
    osm_id = str(row.get("osm_raw_id", "")).strip()
    return f"Unnamed {short_label} ({osm_id})" if osm_id else f"Unnamed {short_label} #{idx + 1}"


def _compute_centroids_wgs84(gdf: gpd.GeoDataFrame) -> tuple[pd.Series, pd.Series]:
    """Compute accurate representative centroids via metric projection (UTM Zone 45N)."""
    if gdf.empty:
        return pd.Series(dtype=float), pd.Series(dtype=float)

    projected = gdf.to_crs(METRIC_CRS)
    centroids_wgs84 = projected.geometry.centroid.to_crs(WGS84_CRS)
    return centroids_wgs84.y.round(6), centroids_wgs84.x.round(6)


def clean_infrastructure_datasets(
    raw_dir: Path = DEFAULT_RAW_DIR,
    processed_dir: Path = DEFAULT_PROCESSED_DIR,
) -> tuple[gpd.GeoDataFrame, gpd.GeoDataFrame]:
    """
    Run Phase 1.1 infrastructure cleaning pipeline and export GeoJSON + CSV deliverables.

    Returns:
        Tuple of (cleaned_assets_gdf, coastal_districts_gdf).
    """
    processed_dir.mkdir(parents=True, exist_ok=True)
    districts_path = raw_dir / "odisha_districts.geojson"
    districts_gdf = load_coastal_districts(districts_path)

    cleaned_frames: list[gpd.GeoDataFrame] = []

    for filename, (category, prefix) in CATEGORY_FILES.items():
        file_path = raw_dir / filename
        if not file_path.exists():
            logger.warning("Missing raw file %s; skipping category %s", file_path, category)
            continue

        gdf = _safe_load_geojson(file_path)
        if gdf.empty:
            continue

        # Spatial join assigns canonical district and clips outside coastal study districts
        joined = gpd.sjoin(gdf, districts_gdf, how="inner", predicate="intersects")
        joined = joined.drop(columns=[c for c in ("index_right",) if c in joined.columns])

        # Deduplicate features that straddle two district borders (keep first match deterministically)
        if "osm_raw_id" in joined.columns and joined["osm_raw_id"].astype(str).str.len().gt(0).all():
            joined = joined.drop_duplicates(subset=["osm_raw_id"]).reset_index(drop=True)
        else:
            joined = joined.reset_index(drop=True)

        if joined.empty:
            continue

        latitudes, longitudes = _compute_centroids_wgs84(joined)

        out = gpd.GeoDataFrame(
            {
                "asset_id": [f"{prefix}_{i + 1:04d}" for i in range(len(joined))],
                "asset_name": [
                    _extract_asset_name(row, category, i) for i, (_, row) in enumerate(joined.iterrows())
                ],
                "category": category,
                "district": joined["district"].values,
                "latitude": latitudes.values,
                "longitude": longitudes.values,
                "capacity_tier": [
                    _infer_capacity_tier(row, category) for _, row in joined.iterrows()
                ],
                "data_source": "OpenStreetMap (Overpass API)",
            },
            geometry=joined.geometry.values,
            crs=WGS84_CRS,
        )
        cleaned_frames.append(out)

    if not cleaned_frames:
        raise RuntimeError("No infrastructure assets remained after cleaning and district clipping.")

    combined = gpd.GeoDataFrame(
        pd.concat(cleaned_frames, ignore_index=True),
        geometry="geometry",
        crs=WGS84_CRS,
    )

    assets_geojson = processed_dir / "infrastructure_assets.geojson"
    assets_csv = processed_dir / "infrastructure_assets.csv"
    districts_out = processed_dir / "odisha_coastal_districts.geojson"

    combined.to_file(assets_geojson, driver="GeoJSON")
    combined[OUTPUT_COLUMNS].to_csv(assets_csv, index=False)
    districts_gdf.to_file(districts_out, driver="GeoJSON")

    return combined, districts_gdf


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(levelname)s: %(message)s")
    assets, districts = clean_infrastructure_datasets()
    print(f"Exported {len(assets)} cleaned assets across {len(districts)} coastal districts.")
    print(assets["category"].value_counts().to_string())
    print("\nAssets per district:")
    print(assets["district"].value_counts().to_string())
