"""
components.py — Reusable Streamlit UI Components & Cached Backend Data Loaders

Project: Chakravyu (HackOdisha, NIT Rourkela)

Provides standardized epistemic disclaimer banners, KPI cards, CSS injection,
and defensively cached data loaders connecting the 6-page frontend to
Modules 1, 2, 3, and 4.
"""

from __future__ import annotations

import sys
from pathlib import Path

import geopandas as gpd
import pandas as pd
import streamlit as st

PROJECT_ROOT = Path(__file__).resolve().parents[2]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from src.modules.cascade_engine import load_dependency_graph

PROCESSED_DIR = PROJECT_ROOT / "data" / "processed"
UI_DIR = Path(__file__).resolve().parent


def inject_styles() -> None:
    """Inject custom CSS design tokens into the active Streamlit page."""
    css_path = UI_DIR / "styles.css"
    if css_path.exists():
        st.markdown(f"<style>{css_path.read_text(encoding='utf-8')}</style>", unsafe_allow_html=True)


def render_hero(title: str, subtitle: str) -> None:
    """Render a consistent navy-blue header banner."""
    st.markdown(
        f"""
        <div class="chakravyu-hero">
            <h1>{title}</h1>
            <p>{subtitle}</p>
        </div>
        """,
        unsafe_allow_html=True,
    )


def render_epistemic_banner(category: str, detail: str, level: str = "info") -> None:
    """Render a mandatory epistemic classification banner (info | warning | alert)."""
    css_cls = "epistemic-banner" if level == "info" else f"epistemic-banner {level}"
    st.markdown(
        f"""
        <div class="{css_cls}">
            <strong>Epistemic Classification — {category}:</strong> {detail}
        </div>
        """,
        unsafe_allow_html=True,
    )


def render_kpi_card(label: str, value: str, subtext: str = "") -> None:
    """Render a styled KPI metric card."""
    sub_html = f'<div class="kpi-sub">{subtext}</div>' if subtext else ""
    st.markdown(
        f"""
        <div class="kpi-card">
            <div class="kpi-label">{label}</div>
            <div class="kpi-value">{value}</div>
            {sub_html}
        </div>
        """,
        unsafe_allow_html=True,
    )


@st.cache_data(show_spinner=False)
def load_csv_safe(filename: str, preserve_na_basin: bool = False) -> pd.DataFrame:
    """Safely load a processed CSV file with caching and defensive error boundary."""
    path = PROCESSED_DIR / filename
    if not path.exists():
        return pd.DataFrame()
    try:
        if preserve_na_basin:
            return pd.read_csv(
                path,
                keep_default_na=False,
                na_values=["", "NaN", "nan", "NULL", "null"],
            )
        return pd.read_csv(path)
    except Exception as exc:
        st.warning(f"Could not load {filename}: {exc}")
        return pd.DataFrame()


@st.cache_data(show_spinner=False)
def load_geojson_safe(filename: str) -> gpd.GeoDataFrame:
    """Safely load a processed GeoJSON file with caching and defensive error boundary."""
    path = PROCESSED_DIR / filename
    if not path.exists():
        return gpd.GeoDataFrame()
    try:
        return gpd.read_file(path)
    except Exception as exc:
        st.warning(f"Could not load {filename}: {exc}")
        return gpd.GeoDataFrame()


@st.cache_resource(show_spinner=False)
def load_cached_graph():
    """Load and cache the NetworkX DiGraph from cleaned nodes and edges."""
    nodes_df = load_csv_safe("infrastructure_assets.csv")
    edges_df = load_csv_safe("dependency_edges.csv")
    if nodes_df.empty or edges_df.empty:
        return None
    return load_dependency_graph(nodes_df, edges_df)
