"""
05_Methodology_Limitations.py — Scientific Guardrails, Architecture & Limitations Page
"""

from __future__ import annotations

import sys
from pathlib import Path

import pandas as pd
import streamlit as st

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from src.ui.components import inject_styles, render_epistemic_banner, render_hero

st.set_page_config(page_title="Methodology & Limitations | Chakravyu", page_icon="📘", layout="wide")
inject_styles()
render_hero(
    "📘 Methodology, Epistemic Guardrails & Limitations",
    "Transparent Data Provenance, Mathematical Formulas, Graph Semantics & Explicit Scope Boundaries",
)

render_epistemic_banner(
    "Non-Predictive Analytical Scope",
    "Chakravyu is an analytical and educational resilience exploration tool — NOT a real-time operational weather forecasting "
    "or emergency dispatch system.",
)

st.subheader("1. Seven Epistemic Classifications")
epistemic_df = pd.DataFrame(
    [
        ("1. Observed Weather Data", "NOAA IBTrACS v04r01 best-tracks & Open-Meteo ERA5 daily rainfall (2018–2024)", "Historical Observation"),
        ("2. Statistical Anomalies", "Parametric Z-score (>2.0), IQR, 95th percentile & IsolationForest rolling windows", "Statistical Anomaly (Derived)"),
        ("3. Geographic Exposure", "Metric distances (EPSG:32645) & 25/50/100 km buffers around storm tracks", "Spatial Proximity / Exposure"),
        ("4. Assumed Dependencies", "Spatial nearest-neighbor heuristics (e.g., Substation <=15 km -> Hospital)", "Modeled Dependency Rule (Assumed)"),
        ("5. Hypothetical Failures", "User-selected seed nodes toggled in the Cascade Simulator", "Hypothetical Initial Disruption (User Input)"),
        ("6. Simulated Cascades", "Deterministic NetworkX BFS traversal with cycle guarding", "Simulated Cascade Output (Illustrative)"),
        ("7. Verified Real-World Impacts", "Post-disaster government/peer-reviewed damage reports (when cited)", "Documented Historical Impact"),
    ],
    columns=["Epistemic Category", "Scientific Basis & Provenance", "Mandatory UI Labeling Rule"],
)
st.dataframe(epistemic_df, use_container_width=True, hide_index=True)

st.subheader("2. Key Mathematical & Geospatial Formulations")
st.markdown(
    """
    - **Metric Projection (`EPSG:32645`):** All Odisha infrastructure geometries and storm `LineString`s are projected to UTM Zone 45N for exact Euclidean distance and buffer radii (`25 km`, `50 km`, `100 km`).
    - **Great-Circle Kinematics:** Track step displacements use the vectorized Haversine formula (`R = 6,371.0 km`) to compute forward translational speed ($v_i = d_i / \\Delta t_i$).
    - **Wind-Averaging Transparency:** IMD 3-minute sustained winds are scaled to 1-minute sustained equivalents (`× 1.08`) where cross-basin comparisons are shown, alongside averaging-invariant central pressure (`hPa`).
    - **Rainfall Anomaly Detection:** Daily district rainfall is evaluated using parametric $Z = (x - \\mu)/\\sigma$, non-parametric IQR ($Q_3 + 1.5 \\cdot \\text{IQR}$), and Scikit-learn `IsolationForest` across 3-day and 7-day rolling sums.
    """
)

st.subheader("3. Explicit Methodological Limitations")
st.markdown(
    """
    1. **Exposure ≠ Physical Failure:** An asset inside a `25 km` storm corridor indicates spatial proximity only, not structural collapse.
    2. **Static Dependency Weights:** Directed edges represent structural functional dependencies rather than dynamic AC load-flow or hydraulic pressure models.
    3. **OpenStreetMap Completeness:** Rural telecom towers and cyclone shelters vary in OSM tagging completeness; unmapped assets cannot appear in proximity or graph queries.
    4. **Deterministic BFS vs. Future GNN Extension:** Chakravyu uses auditable deterministic graph traversal rather than black-box weights; Spatio-Temporal GNNs remain a future extension once labeled outage telemetry is available.
    """
)
