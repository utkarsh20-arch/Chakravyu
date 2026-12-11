"""
rainfall_api.py — Phase 2.3: Cyclone-Linked Rainfall Investigation & Frontend API

Module Owner: Utkarsh (Module 2: Rainfall Intelligence & Weather Analytics)
Project: Chakravyu (HackOdisha, NIT Rourkela)

Correlates temporal rainfall spikes with historical cyclone passage windows
(t0 +/- 72 hours) and exposes chart-ready DataFrames and interactive Plotly
figures for Ritika's Rainfall Intelligence Streamlit page.
"""

from __future__ import annotations

import pandas as pd
import plotly.graph_objects as go

EPISTEMIC_SUBTITLE = (
    "Historical Observation (Open-Meteo ERA5) overlaid with Statistical Anomaly (Derived: Z > 2.0 / 95th Pct)"
)


def _filter_rainfall(
    anomalies_df: pd.DataFrame,
    district: str | None = None,
    date_range: tuple[str, str] | None = None,
) -> pd.DataFrame:
    """Filter rainfall anomalies by optional district and inclusive date range."""
    if anomalies_df.empty:
        return anomalies_df.copy()

    df = anomalies_df.copy()
    if district and district != "All":
        df = df[df["district"] == district]
    if date_range and len(date_range) == 2 and date_range[0] and date_range[1]:
        start, end = str(date_range[0]), str(date_range[1])
        df = df[(df["date"] >= start) & (df["date"] <= end)]
    return df.sort_values(["district", "date"]).reset_index(drop=True)


def compute_cyclone_window_rainfall(
    anomalies_df: pd.DataFrame,
    events_df: pd.DataFrame,
    window_days: int = 3,
) -> pd.DataFrame:
    """
    Quantify cumulative district rainfall in a +/- window_days (+/- 72h) window around
    Bay of Bengal cyclone landfall/peak intensity dates as % of 7-day baseline norm.
    """
    if anomalies_df.empty or events_df.empty:
        return pd.DataFrame(
            columns=["storm_name", "season", "district", "window_rainfall_mm", "pct_of_30d_norm", "max_z_score"]
        )

    regional = events_df[events_df["basin"] == "NI"].copy()
    if regional.empty:
        regional = events_df.copy()

    rain = anomalies_df.copy()
    rain["_dt"] = pd.to_datetime(rain["date"])

    rows: list[dict] = []
    for _, storm in regional.iterrows():
        anchor_str = storm.get("landfall_time") or storm.get("peak_intensity_time")
        if pd.isna(anchor_str) or not str(anchor_str).strip():
            continue
        anchor = pd.to_datetime(anchor_str, utc=True).tz_localize(None).normalize()
        start_dt = anchor - pd.Timedelta(days=window_days)
        end_dt = anchor + pd.Timedelta(days=window_days)

        win = rain[(rain["_dt"] >= start_dt) & (rain["_dt"] <= end_dt)]
        if win.empty:
            continue

        for dist, grp in win.groupby("district"):
            dist_mean = float(rain.loc[rain["district"] == dist, "rainfall_mm"].mean())
            expected_window_norm = max(dist_mean * (2 * window_days + 1), 0.1)
            cum_mm = float(grp["rainfall_mm"].sum())
            rows.append(
                {
                    "storm_name": str(storm["name"]),
                    "season": int(storm["season"]),
                    "anchor_date": anchor.strftime("%Y-%m-%d"),
                    "district": str(dist),
                    "window_rainfall_mm": round(cum_mm, 2),
                    "pct_of_baseline_window_norm": round(100.0 * cum_mm / expected_window_norm, 1),
                    "max_z_score": round(float(grp["z_score"].max()), 2),
                }
            )

    if not rows:
        return pd.DataFrame()
    return pd.DataFrame(rows).sort_values(["season", "window_rainfall_mm"], ascending=[False, False]).reset_index(drop=True)


def get_rainfall_timeseries_fig(
    anomalies_df: pd.DataFrame,
    events_df: pd.DataFrame | None = None,
    district: str | None = None,
    date_range: tuple[str, str] | None = None,
) -> go.Figure:
    """Return daily rainfall time-series figure with 95th-percentile threshold and cyclone markers."""
    df = _filter_rainfall(anomalies_df, district=district, date_range=date_range)
    fig = go.Figure()
    if df.empty:
        fig.update_layout(title="No rainfall records match the selected filter")
        return fig

    agg = df.groupby("date", as_index=False)["rainfall_mm"].mean()
    p95 = float(agg["rainfall_mm"].quantile(0.95))

    fig.add_trace(
        go.Scatter(
            x=agg["date"],
            y=agg["rainfall_mm"],
            mode="lines",
            name="Observed Daily Rainfall (mm)",
            line=dict(color="#1f77b4", width=1.5),
        )
    )
    fig.add_hline(
        y=p95,
        line_dash="dash",
        line_color="#d62728",
        annotation_text=f"95th Pct Threshold ({p95:.1f} mm)",
    )

    if events_df is not None and not events_df.empty:
        regional = events_df[events_df["basin"] == "NI"]
        min_d, max_d = agg["date"].min(), agg["date"].max()
        for _, storm in regional.iterrows():
            anchor_str = storm.get("landfall_time") or storm.get("peak_intensity_time")
            if pd.isna(anchor_str) or not str(anchor_str).strip():
                continue
            d_str = str(anchor_str)[:10]
            if min_d <= d_str <= max_d:
                fig.add_vline(x=d_str, line_dash="dot", line_color="#ff7f0e")
                fig.add_annotation(
                    x=d_str,
                    y=agg["rainfall_mm"].max(),
                    text=f"{storm['name']} ({int(storm['season'])})",
                    showarrow=True,
                    arrowhead=1,
                )

    scope = district if district and district != "All" else "All Coastal Study Districts (Mean)"
    fig.update_layout(
        title=f"Daily Rainfall Time-Series — {scope}<br><sup>{EPISTEMIC_SUBTITLE}</sup>",
        xaxis_title="Date (ISO-8601)",
        yaxis_title="Precipitation (mm/day)",
        template="plotly_white",
    )
    return fig


def get_anomaly_scatter_fig(
    anomalies_df: pd.DataFrame,
    district: str | None = None,
    date_range: tuple[str, str] | None = None,
) -> go.Figure:
    """Return Z-score anomaly scatter profile highlighting extreme events (Z > 2.0)."""
    df = _filter_rainfall(anomalies_df, district=district, date_range=date_range)
    fig = go.Figure()
    if df.empty:
        fig.update_layout(title="No anomaly records match the selected filter")
        return fig

    normal = df[~df["is_z_anomaly"]]
    outliers = df[df["is_z_anomaly"]]

    # Downsample normal points if very large to keep UI snappy
    if len(normal) > 2500:
        normal = normal.iloc[::3]

    fig.add_trace(
        go.Scatter(
            x=normal["date"],
            y=normal["z_score"],
            mode="markers",
            name="Baseline Days (Z ≤ 2.0)",
            marker=dict(color="#636363", size=4, opacity=0.45),
        )
    )
    fig.add_trace(
        go.Scatter(
            x=outliers["date"],
            y=outliers["z_score"],
            mode="markers",
            name="Extreme Anomaly (Z > 2.0)",
            text=outliers["district"] + ": " + outliers["rainfall_mm"].astype(str) + " mm",
            marker=dict(color="#d62728", size=7, opacity=0.85),
        )
    )
    fig.add_hline(y=2.0, line_dash="dash", line_color="#d62728", annotation_text="Z = +2.0 Cutoff")

    fig.update_layout(
        title=f"Rainfall Z-Score Anomaly Profile<br><sup>{EPISTEMIC_SUBTITLE}</sup>",
        xaxis_title="Date",
        yaxis_title="Standardized Z-Score",
        template="plotly_white",
    )
    return fig


def get_distribution_fig(
    anomalies_df: pd.DataFrame,
    district: str | None = None,
) -> go.Figure:
    """Return precipitation distribution histogram showing right-skewed extreme tail."""
    df = _filter_rainfall(anomalies_df, district=district)
    fig = go.Figure()
    if df.empty:
        fig.update_layout(title="No distribution data available")
        return fig

    wet_days = df[df["rainfall_mm"] > 0.5]
    plot_vals = wet_days["rainfall_mm"] if not wet_days.empty else df["rainfall_mm"]

    fig.add_trace(
        go.Histogram(
            x=plot_vals,
            nbinsx=40,
            marker_color="#2b8cbe",
            name="Wet-Day Distribution (>0.5 mm)",
        )
    )
    fig.update_layout(
        title=f"Rainfall Intensity Distribution (Right-Skewed Tail)<br><sup>{EPISTEMIC_SUBTITLE}</sup>",
        xaxis_title="Daily Rainfall (mm)",
        yaxis_title="Day Count",
        template="plotly_white",
    )
    return fig


def get_district_comparison_fig(summary_df: pd.DataFrame) -> go.Figure:
    """Return cross-district comparative bar chart of 95th percentile and peak daily rainfall."""
    fig = go.Figure()
    if summary_df.empty:
        fig.update_layout(title="No district summary data available")
        return fig

    ordered = summary_df.sort_values("max_mm", ascending=True)
    fig.add_trace(
        go.Bar(
            y=ordered["district"],
            x=ordered["max_mm"],
            orientation="h",
            name="Peak Daily Rainfall (mm)",
            marker_color="#08519c",
        )
    )
    fig.add_trace(
        go.Bar(
            y=ordered["district"],
            x=ordered["p95_mm"],
            orientation="h",
            name="95th Percentile (mm)",
            marker_color="#6baed6",
        )
    )
    fig.update_layout(
        barmode="group",
        title=f"District-Level Extreme Rainfall Comparison<br><sup>{EPISTEMIC_SUBTITLE}</sup>",
        xaxis_title="Precipitation (mm/day)",
        template="plotly_white",
    )
    return fig
