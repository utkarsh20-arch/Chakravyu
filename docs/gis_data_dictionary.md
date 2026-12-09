# GIS Data Dictionary — Chakravyu (Module 1: Utkarsh)

## 1. Processed Infrastructure Asset Inventory

- **Files:**
  - `data/processed/infrastructure_assets.geojson` (full geometries in `EPSG:4326`)
  - `data/processed/infrastructure_assets.csv` (tabular inventory with representative centroids)
- **Coordinate Reference System:** `EPSG:4326` (WGS84). Representative centroids for `LineString` and `Polygon` assets are computed in projected metric CRS `EPSG:32645` (UTM Zone 45N) and reprojected to `EPSG:4326`.

| Column | Type | Description | Example |
|--------|------|-------------|---------|
| `asset_id` | `string` | Unique deterministic primary key (`<PREFIX>_<4-digit index>`) | `HOSP_0001`, `POWR_0012` |
| `asset_name` | `string` | Facility/road name from OSM (`name`/`alt_name`/`ref`), or fallback label | `Puri District Hospital` |
| `category` | `string` | One of 7 standardized infrastructure categories | `Hospitals/Healthcare` |
| `district` | `string` | Canonical Odisha coastal study district name | `Balasore`, `Jagatsinghpur` |
| `latitude` | `float` | WGS84 latitude (centroid for lines/polygons) | `19.813521` |
| `longitude` | `float` | WGS84 longitude (centroid for lines/polygons) | `85.831245` |
| `capacity_tier` | `string` | Heuristic tier (`High`, `Medium`, `Standard`) from OSM metadata | `High` |
| `data_source` | `string` | Provenance label | `OpenStreetMap (Overpass API)` |

## 2. Canonical District Key Mapping

Raw OSM district names are normalized so all downstream modules (Daksh's rainfall data, Utkarsh's spatial joins, Amulya's cascade graph, Ritika's UI filters) use identical keys:

| Raw OSM Name | Canonical Key |
|--------------|---------------|
| `Baleshwar` | `Balasore` |
| `Jagatsinghapur` | `Jagatsinghpur` |
| `Khordha` / `Khurda` | `Khordha` |
| `Bhadrak`, `Cuttack`, `Ganjam`, `Kendrapara`, `Puri` | Unchanged |

## 3. Known Data Quality & Completeness Notes

- **Malformed Raw Geometries:** 2 unclosed/2-point polygon rings in `osm_water.geojson` were safely skipped during validation.
- **OSM Coverage Caveat:** OpenStreetMap coverage varies by sector and rural district (e.g., `Cyclone Shelters` contains 11 tagged OSM features); unmapped rural assets are documented as a scope limitation.
