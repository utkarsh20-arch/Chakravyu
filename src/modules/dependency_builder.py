"""
dependency_builder.py — Phase 1.3: Infrastructure Dependency Research & Network Handoff

Module Owner: Utkarsh (Module 1: Infrastructure Intelligence & Geospatial Exposure)
Project: Chakravyu (HackOdisha, NIT Rourkela)

Constructs a structured directed dependency edge dataset (source_id -> target_id)
from cleaned Odisha infrastructure assets using metric nearest-neighbor spatial
queries (SciPy cKDTree in EPSG:32645).

Graph Convention (aligned with Amulya's Cascade Engine):
    An edge u -> v means "asset v functionally depends on asset u"
    (so a disruption at u propagates forward to v).

Epistemic Guardrail:
    All edges represent "Modeled Dependency Rule (Assumed)" derived from civil
    infrastructure resilience heuristics rather than live utility telemetry.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass
from pathlib import Path

import geopandas as gpd
import numpy as np
import pandas as pd
from scipy.spatial import cKDTree

logger = logging.getLogger(__name__)

PROJECT_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_PROCESSED_DIR = PROJECT_ROOT / "data" / "processed"
DEFAULT_DOCS_DIR = PROJECT_ROOT / "docs"

METRIC_CRS = "EPSG:32645"  # UTM Zone 45N (Odisha)
WGS84_CRS = "EPSG:4326"

EDGE_COLUMNS: list[str] = [
    "edge_id",
    "source_id",
    "target_id",
    "dependency_type",
    "distance_km",
    "criticality_weight",
    "assumption_basis",
]


@dataclass(frozen=True)
class DependencyRule:
    """Rule-based spatial heuristic linking an upstream source category to a dependent target."""

    source_category: str
    target_category: str
    dependency_type: str
    max_distance_km: float
    criticality_weight: float
    assumption_basis: str


DEPENDENCY_RULES: tuple[DependencyRule, ...] = (
    DependencyRule(
        source_category="Power Substations/Grids",
        target_category="Hospitals/Healthcare",
        dependency_type="power_supply",
        max_distance_km=15.0,
        criticality_weight=0.95,
        assumption_basis="Modeled Dependency Rule (Assumed): Nearest primary power substation within 15 km supplies grid power to healthcare facility.",
    ),
    DependencyRule(
        source_category="Power Substations/Grids",
        target_category="Water Supply Plants",
        dependency_type="power_supply",
        max_distance_km=15.0,
        criticality_weight=0.90,
        assumption_basis="Modeled Dependency Rule (Assumed): Nearest power substation within 15 km drives water treatment/pumping plant.",
    ),
    DependencyRule(
        source_category="Power Substations/Grids",
        target_category="Telecom Towers",
        dependency_type="power_supply",
        max_distance_km=15.0,
        criticality_weight=0.85,
        assumption_basis="Modeled Dependency Rule (Assumed): Nearest power substation within 15 km provides primary grid feed to telecom tower.",
    ),
    DependencyRule(
        source_category="Power Substations/Grids",
        target_category="Cyclone Shelters",
        dependency_type="power_supply",
        max_distance_km=15.0,
        criticality_weight=0.85,
        assumption_basis="Modeled Dependency Rule (Assumed): Nearest power substation within 15 km supplies lighting and medical backup power to cyclone shelter.",
    ),
    DependencyRule(
        source_category="Water Supply Plants",
        target_category="Hospitals/Healthcare",
        dependency_type="water_supply",
        max_distance_km=15.0,
        criticality_weight=0.85,
        assumption_basis="Modeled Dependency Rule (Assumed): Nearest water plant within 15 km supplies potable/sanitation water to hospital.",
    ),
    DependencyRule(
        source_category="Water Supply Plants",
        target_category="Cyclone Shelters",
        dependency_type="water_supply",
        max_distance_km=15.0,
        criticality_weight=0.80,
        assumption_basis="Modeled Dependency Rule (Assumed): Nearest water plant within 15 km supports shelter drinking and sanitation needs.",
    ),
    DependencyRule(
        source_category="Telecom Towers",
        target_category="Hospitals/Healthcare",
        dependency_type="telecom_backhaul",
        max_distance_km=25.0,
        criticality_weight=0.75,
        assumption_basis="Modeled Dependency Rule (Assumed): Nearest telecom tower within 25 km supports emergency dispatch and hospital communications.",
    ),
    DependencyRule(
        source_category="Telecom Towers",
        target_category="Cyclone Shelters",
        dependency_type="telecom_backhaul",
        max_distance_km=25.0,
        criticality_weight=0.75,
        assumption_basis="Modeled Dependency Rule (Assumed): Nearest telecom tower within 25 km provides emergency coordination connectivity to shelter.",
    ),
    DependencyRule(
        source_category="Bridges",
        target_category="Hospitals/Healthcare",
        dependency_type="transport_access",
        max_distance_km=10.0,
        criticality_weight=0.80,
        assumption_basis="Modeled Dependency Rule (Assumed): Nearest arterial bridge within 10 km enables ambulance and supply access to hospital.",
    ),
    DependencyRule(
        source_category="Bridges",
        target_category="Cyclone Shelters",
        dependency_type="transport_access",
        max_distance_km=10.0,
        criticality_weight=0.85,
        assumption_basis="Modeled Dependency Rule (Assumed): Nearest bridge within 10 km enables coastal evacuation access to cyclone shelter.",
    ),
    DependencyRule(
        source_category="Major Roads",
        target_category="Hospitals/Healthcare",
        dependency_type="transport_access",
        max_distance_km=5.0,
        criticality_weight=0.75,
        assumption_basis="Modeled Dependency Rule (Assumed): Nearest trunk/primary road segment within 5 km connects hospital to arterial corridor.",
    ),
    DependencyRule(
        source_category="Major Roads",
        target_category="Cyclone Shelters",
        dependency_type="transport_access",
        max_distance_km=5.0,
        criticality_weight=0.75,
        assumption_basis="Modeled Dependency Rule (Assumed): Nearest trunk/primary road segment within 5 km connects shelter to evacuation corridor.",
    ),
)


def _prepare_metric_points(assets_gdf: gpd.GeoDataFrame) -> gpd.GeoDataFrame:
    """Reproject assets to EPSG:32645 and extract centroid x, y coordinates in meters."""
    gdf = assets_gdf.copy()
    if gdf.crs is None:
        gdf = gdf.set_crs(WGS84_CRS)
    metric = gdf.to_crs(METRIC_CRS)
    centroids = metric.geometry.centroid
    metric["x_m"] = centroids.x
    metric["y_m"] = centroids.y
    return metric


def build_dependency_edges(
    assets_gdf: gpd.GeoDataFrame,
    rules: tuple[DependencyRule, ...] = DEPENDENCY_RULES,
) -> pd.DataFrame:
    """
    Generate directed dependency edges (source_id -> target_id) using SciPy cKDTree
    nearest-neighbor queries within each rule's maximum spatial threshold.
    """
    if assets_gdf.empty:
        return pd.DataFrame(columns=EDGE_COLUMNS)

    metric_df = _prepare_metric_points(assets_gdf)
    edge_rows: list[dict] = []

    for rule in rules:
        sources = metric_df[metric_df["category"] == rule.source_category].reset_index(drop=True)
        targets = metric_df[metric_df["category"] == rule.target_category].reset_index(drop=True)

        if sources.empty or targets.empty:
            continue

        source_coords = np.column_stack([sources["x_m"].to_numpy(), sources["y_m"].to_numpy()])
        target_coords = np.column_stack([targets["x_m"].to_numpy(), targets["y_m"].to_numpy()])

        tree = cKDTree(source_coords)
        distances_m, source_indices = tree.query(target_coords, k=1)

        max_m = rule.max_distance_km * 1000.0
        for target_idx, (dist_m, src_idx) in enumerate(zip(distances_m, source_indices)):
            if not np.isfinite(dist_m) or dist_m > max_m:
                continue

            src_id = str(sources.loc[int(src_idx), "asset_id"])
            tgt_id = str(targets.loc[int(target_idx), "asset_id"])
            if src_id == tgt_id:
                continue

            edge_rows.append(
                {
                    "source_id": src_id,
                    "target_id": tgt_id,
                    "dependency_type": rule.dependency_type,
                    "distance_km": round(float(dist_m) / 1000.0, 3),
                    "criticality_weight": float(rule.criticality_weight),
                    "assumption_basis": rule.assumption_basis,
                }
            )

    if not edge_rows:
        return pd.DataFrame(columns=EDGE_COLUMNS)

    edges_df = pd.DataFrame(edge_rows)
    edges_df = edges_df.drop_duplicates(subset=["source_id", "target_id", "dependency_type"]).reset_index(drop=True)
    edges_df.insert(0, "edge_id", [f"EDGE_{i + 1:05d}" for i in range(len(edges_df))])
    return edges_df[EDGE_COLUMNS]


def run_dependency_builder(
    processed_dir: Path = DEFAULT_PROCESSED_DIR,
) -> pd.DataFrame:
    """Load cleaned infrastructure assets, build dependency edges, and export CSV."""
    assets_path = processed_dir / "infrastructure_assets.geojson"
    assets_gdf = gpd.read_file(assets_path)
    edges_df = build_dependency_edges(assets_gdf)

    out_path = processed_dir / "dependency_edges.csv"
    edges_df.to_csv(out_path, index=False)
    return edges_df


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(levelname)s: %(message)s")
    edges = run_dependency_builder()
    print(f"Generated {len(edges)} directed dependency edges.")
    print("\nEdges by dependency_type:")
    print(edges["dependency_type"].value_counts().to_string())
