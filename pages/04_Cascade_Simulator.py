"""
04_Cascade_Simulator.py — Interactive Infrastructure Cascade Simulator & Scenario Comparison Page

Integrated directly with Amulya's Module 4 backend:
- src/modules/cascade_engine.py (load_dependency_graph, simulate_cascade)
- src/modules/scenario_comparator.py (compare_scenarios)
- src/modules/cascade_api.py (plot_stage_propagation, plot_sector_impact, plot_dependency_network)
"""

from __future__ import annotations

import sys
from pathlib import Path

import pandas as pd
import streamlit as st

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from src.modules.cascade_api import (
    plot_dependency_network,
    plot_sector_impact,
    plot_stage_propagation,
)
from src.modules.cascade_engine import simulate_cascade
from src.modules.scenario_comparator import compare_scenarios
from src.ui.components import (
    inject_styles,
    load_cached_graph,
    render_epistemic_banner,
    render_hero,
    render_kpi_card,
)

st.set_page_config(page_title="Cascade Simulator | Chakravyu", page_icon="⚡", layout="wide")
inject_styles()
render_hero(
    "⚡ Infrastructure Dependency Cascade Simulator",
    "Deterministic NetworkX BFS Disruption Propagation, Pre-Impact Triage & Side-by-Side Scenario Comparison",
)

render_epistemic_banner(
    "Hypothetical Initial Disruption & Simulated Cascade Output (Illustrative)",
    "Seed failures are user-selected hypothetical inputs. Downstream impacts represent deterministic graph traversal under "
    "assumed dependency rules — NOT real-time utility telemetry or operational disaster forecasting.",
    level="alert",
)

G = load_cached_graph()
if G is None or G.number_of_nodes() == 0:
    st.warning("Infrastructure dependency graph could not be loaded from `data/processed/`.")
    st.stop()

upstream_nodes = sorted((u for u in G.nodes() if G.out_degree(u) > 0), key=lambda n: G.out_degree(n), reverse=True)
node_labels = {
    n: f"{n} — {G.nodes[n].get('name', n)} [{G.nodes[n].get('category', '')}, {G.nodes[n].get('district', '')}] (deg={G.out_degree(n)})"
    for n in upstream_nodes
}
label_to_id = {v: k for k, v in node_labels.items()}
all_labels = list(node_labels.values())

with st.sidebar:
    st.header("🎛️ Simulation Controls")
    default_a = [all_labels[0]] if all_labels else []
    default_b = all_labels[:2] if len(all_labels) >= 2 else default_a

    sel_a = st.multiselect("Scenario A — Hypothetical Seed Nodes", all_labels, default=default_a)
    sel_b = st.multiselect("Scenario B — Comparison Seed Nodes", all_labels, default=default_b)
    max_stages = st.slider("Max Cascade Depth (Stages)", min_value=1, max_value=6, value=4)
    min_weight = st.slider("Minimum Criticality Weight", min_value=0.0, max_value=1.0, value=0.7, step=0.05)

seeds_a = [label_to_id[s] for s in sel_a]
seeds_b = [label_to_id[s] for s in sel_b]

tab1, tab2 = st.tabs(["🔎 Single-Scenario Cascade (Scenario A)", "⚖️ Side-by-Side Scenario Comparison (A vs B)"])

with tab1:
    if not seeds_a:
        st.info("Select at least one hypothetical seed node in the sidebar to run the simulation.")
    else:
        res_a = simulate_cascade(G, seeds_a, max_stages=max_stages, min_weight=min_weight)
        m = res_a["summary_metrics"]

        hospitals_impacted = sum(
            1 for n in res_a["visited_stage"] if G.nodes[n].get("category") == "Hospitals/Healthcare"
        )
        shelters_impacted = sum(
            1 for n in res_a["visited_stage"] if G.nodes[n].get("category") == "Cyclone Shelters"
        )

        c1, c2, c3, c4 = st.columns(4)
        with c1:
            render_kpi_card("Total Affected Assets", f"{m['total_affected']}", f"Seeds: {m['initial_failures']}")
        with c2:
            render_kpi_card("Stage 1 (Direct)", f"{m['direct_impacts']}", "Immediate Dependents")
        with c3:
            render_kpi_card("Stage 2+ (Indirect)", f"{m['indirect_impacts']}", f"Max Depth: {m['max_cascade_depth']}")
        with c4:
            render_kpi_card("Hospitals & Shelters", f"{hospitals_impacted + shelters_impacted}", f"Hosp: {hospitals_impacted} | Shelt: {shelters_impacted}")

        st.markdown("")
        st.plotly_chart(plot_dependency_network(G, res_a), use_container_width=True)

        path_rows = [
            {
                "Stage": res_a["visited_stage"][node_id],
                "Asset ID": node_id,
                "Asset Name": G.nodes[node_id].get("name", node_id),
                "Category": G.nodes[node_id].get("category", ""),
                "District": G.nodes[node_id].get("district", ""),
                "Shortest Impact Path": " → ".join(path),
            }
            for node_id, path in res_a["impact_paths"].items()
        ]
        st.subheader("🛤️ Shortest Disruption Paths")
        st.dataframe(pd.DataFrame(path_rows).sort_values("Stage"), use_container_width=True, hide_index=True)

with tab2:
    if not seeds_a or not seeds_b:
        st.info("Select seed nodes for both Scenario A and Scenario B in the sidebar to compare.")
    else:
        comp = compare_scenarios(G, seeds_a, seeds_b, max_stages=max_stages, min_weight=min_weight)
        col1, col2 = st.columns(2)
        with col1:
            st.plotly_chart(plot_stage_propagation(comp), use_container_width=True)
        with col2:
            if not comp["sector_df"].empty:
                st.plotly_chart(plot_sector_impact(comp), use_container_width=True)

        st.subheader("📊 Scenario A vs. Scenario B Delta Metrics")
        st.dataframe(comp["comparison_df"], use_container_width=True, hide_index=True)
        if not comp["sector_df"].empty:
            st.subheader("🏥 Sector-Wise Direct vs. Indirect Breakdown")
            st.dataframe(comp["sector_df"], use_container_width=True, hide_index=True)
