"""
01_Rainfall_Intelligence.py — Rainfall Intelligence & Weather Analytics Page
"""

from __future__ import annotations

import sys
from pathlib import Path

import streamlit as st

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from src.modules.rainfall_api import (
    compute_cyclone_window_rainfall,
    get_anomaly_scatter_fig,
    get_distribution_fig,
    get_district_comparison_fig,
    get_rainfall_timeseries_fig,
)
from src.ui.components import (
    inject_styles,
    load_csv_safe,
    render_epistemic_banner,
    render_hero,
    render_kpi_card,
)

st.set_page_config(page_title="Rainfall Intelligence | Chakravyu", page_icon="🌧️", layout="wide")
inject_styles()
render_hero(
    "🌧️ Rainfall Intelligence & Anomaly Analytics",
    "Odisha Coastal District Precipitation Distributions, Z-Score / IQR / IsolationForest Outliers & Cyclone Passage Spikes",
)

render_epistemic_banner(
    "Historical Observation & Statistical Anomaly (Derived)",
    "Daily rainfall totals are Open-Meteo ERA5 observations (2018–2024). Anomaly flags (Z > 2.0, IQR, 95th percentile, IsolationForest) "
    "are derived mathematically against the 7-year coastal baseline.",
)

anomalies_df = load_csv_safe("rainfall_anomalies.csv")
summary_df = load_csv_safe("district_rainfall_summary.csv")
events_df = load_csv_safe("cyclone_events_summary.csv", preserve_na_basin=True)

if anomalies_df.empty or summary_df.empty:
    st.warning("Processed rainfall datasets not found in `data/processed/`.")
    st.stop()

with st.sidebar:
    st.header("🔍 Rainfall Filters")
    districts = ["All"] + sorted(summary_df["district"].unique().tolist())
    selected_district = st.selectbox("Select District", districts)

    min_date = str(anomalies_df["date"].min())
    max_date = str(anomalies_df["date"].max())
    start_date = st.text_input("Start Date (YYYY-MM-DD)", value=min_date)
    end_date = st.text_input("End Date (YYYY-MM-DD)", value=max_date)

filtered_summary = summary_df if selected_district == "All" else summary_df[summary_df["district"] == selected_district]
c1, c2, c3, c4 = st.columns(4)
with c1:
    render_kpi_card("Districts Selected", f"{len(filtered_summary)}", "Canonical Study Keys")
with c2:
    render_kpi_card("Peak Daily Rainfall", f"{filtered_summary['max_mm'].max():.1f} mm", "Max Observed")
with c3:
    render_kpi_card("95th Percentile", f"{filtered_summary['p95_mm'].mean():.1f} mm", "Extreme Threshold")
with c4:
    render_kpi_card("Z > 2.0 Anomaly Days", f"{int(filtered_summary['z_anomaly_days'].sum())}", "7-Year Baseline")

st.markdown("")
col1, col2 = st.columns(2)
with col1:
    st.plotly_chart(
        get_rainfall_timeseries_fig(anomalies_df, events_df, selected_district, (start_date, end_date)),
        use_container_width=True,
    )
with col2:
    st.plotly_chart(
        get_anomaly_scatter_fig(anomalies_df, selected_district, (start_date, end_date)),
        use_container_width=True,
    )

col3, col4 = st.columns(2)
with col3:
    st.plotly_chart(get_distribution_fig(anomalies_df, selected_district), use_container_width=True)
with col4:
    st.plotly_chart(get_district_comparison_fig(summary_df), use_container_width=True)

st.subheader("🌀 Cyclone-Window Cumulative Rainfall (±72 Hours Around Landfall/Peak)")
win_df = compute_cyclone_window_rainfall(anomalies_df, events_df)
if selected_district != "All" and not win_df.empty:
    win_df = win_df[win_df["district"] == selected_district]

if not win_df.empty:
    st.dataframe(win_df, use_container_width=True, hide_index=True)
    st.download_button(
        "⬇️ Download Cyclone-Window Rainfall CSV",
        data=win_df.to_csv(index=False).encode("utf-8"),
        file_name="cyclone_window_rainfall.csv",
        mime="text/csv",
    )
else:
    st.info("No cyclone-window rainfall records for the selected filter.")
