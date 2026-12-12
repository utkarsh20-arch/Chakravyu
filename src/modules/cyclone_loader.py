"""
cyclone_loader.py — Phase 3.1: NOAA IBTrACS Exploration, Cohort Selection & Track Processing

Module Owner: Utkarsh (Module 3: Global Cyclone & Hurricane Intelligence)
Project: Chakravyu (HackOdisha, NIT Rourkela)

Loads NOAA NCEI IBTrACS v04r01 basin CSVs (NI, SI, NA), filters to a curated
comparative cohort of 8 tropical cyclones/hurricanes across Bay of Bengal,
broader Indian Ocean, and North Atlantic, normalizes coordinates/timestamps/wind/pressure,
and exports clean tabular CSV and GeoJSON LineString trajectories.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass
from pathlib import Path

import geopandas as gpd
import pandas as pd
from shapely.geometry import LineString

logger = logging.getLogger(__name__)

PROJECT_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_RAW_DIR = PROJECT_ROOT / "data" / "raw"
DEFAULT_PROCESSED_DIR = PROJECT_ROOT / "data" / "processed"

WGS84_CRS = "EPSG:4326"
IMD_3MIN_TO_1MIN_FACTOR = 1.08  # Harper et al. (2010) / WMO wind-averaging conversion


@dataclass(frozen=True)
class CuratedStorm:
    """Metadata for a storm in Chakravyu's multi-basin comparative cohort."""

    sid: str
    name: str
    season: int
    basin: str
    cohort_group: str
    csv_filename: str


CURATED_COHORT: tuple[CuratedStorm, ...] = (
    CuratedStorm("2019116N02090", "FANI", 2019, "NI", "Bay of Bengal (Odisha)", "ibtracs.NI.list.v04r01.csv"),
    CuratedStorm("2020136N10088", "AMPHAN", 2020, "NI", "Bay of Bengal (Odisha)", "ibtracs.NI.list.v04r01.csv"),
    CuratedStorm("2021143N15090", "YAAS", 2021, "NI", "Bay of Bengal (Odisha)", "ibtracs.NI.list.v04r01.csv"),
    CuratedStorm("2024295N15092", "DANA", 2024, "NI", "Bay of Bengal (Odisha)", "ibtracs.NI.list.v04r01.csv"),
    CuratedStorm("2021133N10071", "TAUKTAE", 2021, "NI", "Broader Indian Ocean", "ibtracs.NI.list.v04r01.csv"),
    CuratedStorm("2019063S18038", "IDAI", 2019, "SI", "Broader Indian Ocean", "ibtracs.SI.list.v04r01.csv"),
    CuratedStorm("2022266N12294", "IAN", 2022, "NA", "North Atlantic", "ibtracs.NA.list.v04r01.csv"),
    CuratedStorm("2017260N12310", "MARIA", 2017, "NA", "North Atlantic", "ibtracs.NA.list.v04r01.csv"),
)

IBTRACS_USECOLS: list[str] = [
    "SID",
    "SEASON",
    "BASIN",
    "SUBBASIN",
    "NAME",
    "ISO_TIME",
    "LAT",
    "LON",
    "DIST2LAND",
    "WMO_WIND",
    "USA_WIND",
    "NEWDELHI_WIND",
    "WMO_PRES",
    "USA_PRES",
    "NEWDELHI_PRES",
]

CLEAN_TRACK_COLUMNS: list[str] = [
    "sid",
    "name",
    "season",
    "basin",
    "subbasin",
    "cohort_group",
    "iso_time",
    "lat",
    "lon",
    "wind_kt",
    "wind_kt_1min_eq",
    "pressure_hpa",
    "dist2land_km",
    "data_source",
]


def _normalize_cohort_rows(raw_df: pd.DataFrame, storm: CuratedStorm) -> pd.DataFrame:
    """Normalize IBTrACS rows for a single curated storm into Chakravyu schema."""
    sub = raw_df[raw_df["SID"] == storm.sid].copy()
    if sub.empty:
        raise ValueError(f"Storm {storm.name} ({storm.sid}) not found in {storm.csv_filename}")

    for col in ("LAT", "LON", "DIST2LAND", "WMO_WIND", "USA_WIND", "NEWDELHI_WIND", "WMO_PRES", "USA_PRES", "NEWDELHI_PRES"):
        sub[col] = pd.to_numeric(sub[col], errors="coerce")

    sub["iso_time"] = pd.to_datetime(sub["ISO_TIME"], utc=True, errors="coerce")
    sub = sub.dropna(subset=["iso_time", "LAT", "LON"]).sort_values("iso_time").reset_index(drop=True)

    # Prefer WMO_WIND for agency-reported wind; fallback to NEWDELHI_WIND or USA_WIND
    wind_kt = sub["WMO_WIND"].combine_first(sub["NEWDELHI_WIND"]).combine_first(sub["USA_WIND"])
    # 1-min sustained equivalent: prefer USA_WIND (1-min), else scale 3-min IMD wind
    wind_1min = sub["USA_WIND"].combine_first(sub["NEWDELHI_WIND"] * IMD_3MIN_TO_1MIN_FACTOR).combine_first(sub["WMO_WIND"])

    # Central sea-level pressure (hPa / mb) is averaging-period independent
    pressure_hpa = sub["WMO_PRES"].combine_first(sub["NEWDELHI_PRES"]).combine_first(sub["USA_PRES"])

    subbasin = sub["SUBBASIN"].fillna("").astype(str).replace({"nan": "", "MM": ""})
    if not subbasin.str.len().gt(0).any():
        subbasin = storm.basin

    out = pd.DataFrame(
        {
            "sid": storm.sid,
            "name": storm.name,
            "season": int(storm.season),
            "basin": storm.basin,
            "subbasin": subbasin,
            "cohort_group": storm.cohort_group,
            "iso_time": sub["iso_time"].dt.strftime("%Y-%m-%dT%H:%M:%SZ"),
            "lat": sub["LAT"].round(4),
            "lon": sub["LON"].round(4),
            "wind_kt": wind_kt.round(1),
            "wind_kt_1min_eq": wind_1min.round(1),
            "pressure_hpa": pressure_hpa.round(1),
            "dist2land_km": sub["DIST2LAND"].round(1),
            "data_source": "Historical Observation (NOAA IBTrACS v04r01)",
        }
    )
    return out[CLEAN_TRACK_COLUMNS]


def build_track_geometries(tracks_df: pd.DataFrame) -> gpd.GeoDataFrame:
    """Convert chronological track point sequences into LineString geometries per storm."""
    records: list[dict] = []
    for sid, group in tracks_df.groupby("sid", sort=False):
        ordered = group.sort_values("iso_time")
        coords = list(zip(ordered["lon"].astype(float), ordered["lat"].astype(float)))
        if len(coords) < 2:
            continue
        first = ordered.iloc[0]
        records.append(
            {
                "sid": str(sid),
                "name": str(first["name"]),
                "season": int(first["season"]),
                "basin": str(first["basin"]),
                "subbasin": str(first["subbasin"]),
                "cohort_group": str(first["cohort_group"]),
                "point_count": int(len(ordered)),
                "data_source": str(first["data_source"]),
                "geometry": LineString(coords),
            }
        )
    return gpd.GeoDataFrame(records, geometry="geometry", crs=WGS84_CRS)


def load_curated_cyclones(
    raw_dir: Path = DEFAULT_RAW_DIR,
    processed_dir: Path = DEFAULT_PROCESSED_DIR,
    cohort: tuple[CuratedStorm, ...] = CURATED_COHORT,
) -> tuple[pd.DataFrame, gpd.GeoDataFrame]:
    """Load curated IBTrACS storms, normalize schema, and export CSV + GeoJSON."""
    processed_dir.mkdir(parents=True, exist_ok=True)

    # Cache loaded basin CSVs so NI/NA files are read only once
    basin_cache: dict[str, pd.DataFrame] = {}
    frames: list[pd.DataFrame] = []

    for storm in cohort:
        if storm.csv_filename not in basin_cache:
            csv_path = raw_dir / storm.csv_filename
            if not csv_path.exists():
                raise FileNotFoundError(f"Missing IBTrACS source file: {csv_path}")
            basin_cache[storm.csv_filename] = pd.read_csv(
                csv_path,
                skiprows=[1],
                usecols=IBTRACS_USECOLS,
                low_memory=False,
            )
        frames.append(_normalize_cohort_rows(basin_cache[storm.csv_filename], storm))

    tracks_df = pd.concat(frames, ignore_index=True)
    tracks_gdf = build_track_geometries(tracks_df)

    tracks_df.to_csv(processed_dir / "cyclone_tracks_clean.csv", index=False)
    tracks_gdf.to_file(processed_dir / "cyclone_tracks_clean.geojson", driver="GeoJSON")
    return tracks_df, tracks_gdf


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(levelname)s: %(message)s")
    df, gdf = load_curated_cyclones()
    print(f"Exported {len(df)} track points across {len(gdf)} storms.")
    print(gdf[["sid", "name", "season", "basin", "cohort_group", "point_count"]].to_string(index=False))
