from __future__ import annotations

import json
import math
from functools import lru_cache
from pathlib import Path
from typing import Any

import pandas as pd
from fastapi import FastAPI, HTTPException
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, ConfigDict, Field

from src.modules.cascade_engine import load_dependency_graph, simulate_cascade
from src.modules.scenario_comparator import compare_scenarios

PROJECT_ROOT = Path(__file__).resolve().parent
PROCESSED_DIR = PROJECT_ROOT / "data" / "processed"
FRONTEND_DIST = PROJECT_ROOT / "frontend" / "dist"

app = FastAPI(title="Chakravyu API")


class CascadeRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    scenario_a_seeds: list[str] = Field(min_length=1, max_length=50)
    scenario_b_seeds: list[str] = Field(min_length=1, max_length=50)
    max_stages: int = Field(ge=0, le=6)
    min_weight: float = Field(ge=0, le=1)


def _read_csv(filename: str) -> pd.DataFrame:
    path = PROCESSED_DIR / filename
    if not path.is_file():
        raise FileNotFoundError(f"Required processed dataset is missing: {path}")
    return pd.read_csv(path, keep_default_na=False, na_values=["", "NaN", "nan", "NULL", "null"])


def _number(value: Any) -> float:
    number = pd.to_numeric(value, errors="coerce")
    return float(number) if pd.notna(number) and math.isfinite(float(number)) else 0.0


@lru_cache(maxsize=1)
def _load_graph():
    assets = _read_csv("infrastructure_assets.csv")
    edges = _read_csv("dependency_edges.csv")
    return load_dependency_graph(assets, edges)


def build_dashboard_data() -> dict[str, Any]:
    storms_df = _read_csv("cyclone_events_summary.csv")
    steps_df = _read_csv("cyclone_track_steps.csv")
    rainfall_df = _read_csv("rainfall_anomalies.csv")
    rainfall_summary_df = _read_csv("district_rainfall_summary.csv")
    assets_df = _read_csv("infrastructure_exposure_summary.csv")
    edges_df = _read_csv("dependency_edges.csv")

    storms = []
    for row in storms_df.to_dict("records"):
        sid = str(row["sid"])
        track = steps_df[steps_df["sid"].astype(str) == sid].sort_values("iso_time")
        storms.append(
            {
                "name": str(row["name"]).title(),
                "year": int(row["season"]),
                "basin": str(row["cohort_group"]),
                "wind": _number(row["peak_wind_kt"]),
                "pressure": _number(row["min_pressure_hpa"]),
                "speed": _number(row["avg_speed_kmh"]),
                "hours": _number(row["duration_hours"]),
                "landfall": str(row["landfall_time"]),
                "points": [
                    [
                        _number(point.lon),
                        _number(point.lat),
                        _number(point.wind_kt),
                        _number(point.pressure_hpa),
                    ]
                    for point in track.itertuples()
                ],
            }
        )

    summary_by_district = rainfall_summary_df.set_index("district").to_dict("index")
    rain = []
    for district, group in rainfall_df.groupby("district", sort=True):
        summary = summary_by_district.get(district, {})
        rain.append(
            {
                "name": str(district),
                "mean": _number(summary.get("mean_mm", 0)),
                "max": _number(summary.get("max_mm", 0)),
                "p95": _number(summary.get("p95_mm", 0)),
                "daily": [
                    [
                        str(row.date),
                        _number(row.rainfall_mm),
                        _number(row.z_score),
                        int(row.is_z_anomaly)
                        | (int(row.is_iqr_anomaly) << 1)
                        | (int(row.is_p95_anomaly) << 2)
                        | (int(row.is_isoforest_anomaly) << 3),
                    ]
                    for row in group.sort_values("date").itertuples()
                ],
            }
        )

    geojson_path = PROCESSED_DIR / "odisha_coastal_districts.geojson"
    if not geojson_path.is_file():
        raise FileNotFoundError(f"Required processed dataset is missing: {geojson_path}")
    geojson = json.loads(geojson_path.read_text(encoding="utf-8"))
    boundaries = []
    for feature in geojson.get("features", []):
        geometry = feature.get("geometry") or {}
        coordinates = geometry.get("coordinates", [])
        polygons = [coordinates] if geometry.get("type") == "Polygon" else coordinates
        rings = [ring for polygon in polygons for ring in polygon[:1]]
        boundaries.append(
            {
                "name": str(feature.get("properties", {}).get("district", "Unknown")),
                "rings": rings,
            }
        )

    assets = [
        [
            str(row.asset_id),
            str(row.asset_name),
            str(row.category),
            str(row.district),
            _number(row.longitude),
            _number(row.latitude),
            _number(row.min_track_distance_km),
            str(row.nearest_storm_name),
        ]
        for row in assets_df.itertuples()
    ]

    graph = _load_graph()
    simulator_nodes = [
        {
            "id": str(node),
            "label": (
                f"{node} — {data.get('name', node)} "
                f"[{data.get('category', '')}, {data.get('district', '')}]"
            ),
        }
        for node, data in sorted(
            graph.nodes(data=True),
            key=lambda item: (-graph.out_degree(item[0]), str(item[0])),
        )
        if graph.out_degree(node) > 0
    ]

    return {
        "storms": storms,
        "rain": rain,
        "boundaries": boundaries,
        "assets": assets,
        "edges": len(edges_df),
        "rainCount": len(rainfall_df),
        "simulatorNodes": simulator_nodes,
    }


def _serialize_scenario(graph, result: dict[str, Any]) -> dict[str, Any]:
    paths = []
    for node, path in result["impact_paths"].items():
        data = graph.nodes[node]
        paths.append(
            {
                "id": str(node),
                "name": str(data.get("name", node)),
                "category": str(data.get("category", "Unknown")),
                "district": str(data.get("district", "Unknown")),
                "stage": int(result["visited_stage"][node]),
                "path": [str(item) for item in path],
            }
        )
    paths.sort(key=lambda item: (item["stage"], item["name"], item["id"]))

    return {
        "summary_metrics": result["summary_metrics"],
        "stage_breakdown": [
            {"stage": stage, "count": len(nodes)}
            for stage, nodes in sorted(result["stage_breakdown"].items())
        ],
        "impact_paths": paths,
    }


def simulate_scenarios(request: CascadeRequest) -> dict[str, Any]:
    graph = _load_graph()
    try:
        comparison = compare_scenarios(
            graph,
            request.scenario_a_seeds,
            request.scenario_b_seeds,
            max_stages=request.max_stages,
            min_weight=request.min_weight,
        )
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc

    return {
        "scenario_a": _serialize_scenario(graph, comparison["scenario_a"]),
        "scenario_b": _serialize_scenario(graph, comparison["scenario_b"]),
        "comparison_metrics": comparison["comparison_df"].to_dict(orient="records"),
        "sector_impacts": comparison["sector_df"].to_dict(orient="records"),
    }


@app.get("/api/dashboard")
def dashboard_data() -> dict[str, Any]:
    try:
        return build_dashboard_data()
    except FileNotFoundError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc


@app.post("/api/cascade/simulate")
def cascade_simulation(request: CascadeRequest) -> dict[str, Any]:
    try:
        return simulate_scenarios(request)
    except FileNotFoundError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc


if FRONTEND_DIST.is_dir():
    app.mount("/", StaticFiles(directory=FRONTEND_DIST, html=True), name="frontend")
