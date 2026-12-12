
from collections import Counter

import plotly.graph_objects as go

from plotly.subplots import make_subplots

import networkx as nx

def plot_stage_propagation(comparison_results):
    """
    Create a stacked bar chart comparing cascade propagation
    across Scenario A and Scenario B.
    """

    scenario_a = comparison_results["scenario_a"]
    scenario_b = comparison_results["scenario_b"]

    counts_a = Counter(scenario_a["visited_stage"].values())
    counts_b = Counter(scenario_b["visited_stage"].values())

    max_stage = max(
        max(counts_a.keys(), default=0),
        max(counts_b.keys(), default=0),
    )

    fig = go.Figure()

    for stage in range(max_stage + 1):
        fig.add_trace(
            go.Bar(
                name=f"Stage {stage}",
                x=["Scenario A", "Scenario B"],
                y=[
                    counts_a.get(stage, 0),
                    counts_b.get(stage, 0),
                ],
            )
        )

    fig.update_layout(
        title="Stage-wise Cascade Propagation: Scenario A vs Scenario B",
        xaxis_title="Disruption Scenario",
        yaxis_title="Number of Affected Infrastructure Assets",
        barmode="stack",
        template="plotly_white",
        legend=dict(
            title="Cascade Stage",
            traceorder="normal",
        ),
    )

    return fig





def plot_sector_impact(comparison_results):
    """Professional horizontal comparison of sector impacts."""

    sector_df = comparison_results["sector_df"].copy()

    if sector_df.empty:
        raise ValueError("No sector impact data available.")

    required = [
        "sector",
        "scenario_a_direct",
        "scenario_a_indirect",
        "scenario_b_direct",
        "scenario_b_indirect",
    ]

    missing = [c for c in required if c not in sector_df.columns]
    if missing:
        raise ValueError(f"Missing columns: {missing}")

    # Sort sectors by total impact across both scenarios
    sector_df["total"] = (
        sector_df["scenario_a_direct"]
        + sector_df["scenario_a_indirect"]
        + sector_df["scenario_b_direct"]
        + sector_df["scenario_b_indirect"]
    )

    sector_df = sector_df.sort_values("total", ascending=True)

    fig = make_subplots(
        rows=1,
        cols=2,
        shared_yaxes=True,
        subplot_titles=(
            "Scenario A — Direct vs Indirect",
            "Scenario B — Direct vs Indirect",
        ),
        horizontal_spacing=0.16,
    )

    panels = [
        ("scenario_a", 1),
        ("scenario_b", 2),
    ]

    colors = {
        "Direct": "#24527A",
        "Indirect": "#E5A642",
    }

    for scenario, col in panels:
        direct = sector_df[f"{scenario}_direct"]
        indirect = sector_df[f"{scenario}_indirect"]

        fig.add_trace(
            go.Bar(
                y=sector_df["sector"],
                x=direct,
                orientation="h",
                name="Direct impact",
                marker_color=colors["Direct"],
                text=direct.where(direct > 0, ""),
                textposition="inside",
                showlegend=(col == 1),
                hovertemplate=(
                    "<b>%{y}</b><br>"
                    "Directly affected: %{x}<extra></extra>"
                ),
            ),
            row=1,
            col=col,
        )

        fig.add_trace(
            go.Bar(
                y=sector_df["sector"],
                x=indirect,
                orientation="h",
                name="Indirect impact",
                marker_color=colors["Indirect"],
                text=indirect.where(indirect > 0, ""),
                textposition="inside",
                showlegend=(col == 1),
                hovertemplate=(
                    "<b>%{y}</b><br>"
                    "Indirectly affected: %{x}<extra></extra>"
                ),
            ),
            row=1,
            col=col,
        )

    fig.update_layout(
        title=dict(
            text="Odisha Infrastructure — Sector Impact Analysis",
            x=0.5,
            xanchor="center",
            font=dict(size=22, color="#18324B"),
        ),
        barmode="stack",
        template="plotly_white",
        height=max(550, 100 + len(sector_df) * 48),
        paper_bgcolor="white",
        plot_bgcolor="white",
        font=dict(family="Arial", color="#263B50"),
        legend=dict(
            orientation="h",
            y=1.08,
            x=0.5,
            xanchor="center",
        ),
        margin=dict(l=150, r=45, t=130, b=75),
    )

    fig.update_xaxes(
        title_text="Affected infrastructure assets",
        rangemode="tozero",
        nticks=6,
        gridcolor="#E8EDF2",
        tickformat="d",
    )

    fig.update_yaxes(
        title_text="",
        showgrid=False,
        automargin=True,
    )

    return fig




def plot_dependency_network(G, cascade_result, max_nodes=150):
    """
    Stage-based infrastructure dependency network.
    Left-to-right layout: initial failure -> direct -> indirect.
    """

    visited_stage = cascade_result["visited_stage"]

    if not visited_stage:
        raise ValueError("No affected infrastructure assets to display.")

    # Keep only affected nodes
    affected = [n for n in visited_stage if n in G]
    subgraph = G.subgraph(affected).copy()

    original_count = len(subgraph)

    # Limit large networks while retaining initial failures
    if len(subgraph) > max_nodes:
        seeds = [n for n in affected if visited_stage[n] == 0]
        others = [n for n in affected if n not in seeds]

        others.sort(
            key=lambda n: (
                visited_stage[n],
                str(n),
            )
        )

        selected = seeds + others[:max(0, max_nodes - len(seeds))]
        subgraph = G.subgraph(selected).copy()

    # Group nodes by cascade stage
    stages = {}

    for node in subgraph.nodes():
        stage = visited_stage[node]
        stages.setdefault(stage, []).append(node)

    for stage in stages:
        stages[stage].sort(
            key=lambda n: (
                str(G.nodes[n].get("district", "")),
                str(G.nodes[n].get("category", "")),
                str(n),
            )
        )

    # Assign fixed stage columns and evenly spaced vertical positions
    positions = {}

    for stage, nodes in stages.items():
        count = len(nodes)

        for index, node in enumerate(nodes):
            y = (count - 1) / 2 - index
            positions[node] = (stage * 3.5, y)

    fig = go.Figure()

    # Draw dependency connections
    edge_x, edge_y = [], []

    for source, target in subgraph.edges():
        x0, y0 = positions[source]
        x1, y1 = positions[target]

        edge_x.extend([x0, x1, None])
        edge_y.extend([y0, y1, None])

        # Arrow points from provider to dependent
        fig.add_annotation(
            x=x1,
            y=y1,
            ax=x0,
            ay=y0,
            xref="x",
            yref="y",
            axref="x",
            ayref="y",
            showarrow=True,
            arrowhead=2,
            arrowsize=1,
            arrowwidth=1,
            arrowcolor="#AAB7C4",
            opacity=0.55,
        )

    fig.add_trace(
        go.Scatter(
            x=edge_x,
            y=edge_y,
            mode="lines",
            line=dict(color="#C2CDD7", width=1),
            hoverinfo="none",
            name="Dependencies",
        )
    )

    # Separate node traces give a clear stage legend
    stage_colors = {
        0: "#244A73",
        1: "#087F73",
        2: "#E5A642",
        3: "#D66B4D",
        4: "#B84A62",
        5: "#7955A1",
    }

    for stage in sorted(stages):
        nodes = stages[stage]

        x_values = [positions[n][0] for n in nodes]
        y_values = [positions[n][1] for n in nodes]

        hover = []

        for node in nodes:
            data = G.nodes[node]

            hover.append(
                f"<b>{data.get('name', str(node))}</b><br>"
                f"Asset ID: {node}<br>"
                f"Sector: {data.get('category', 'Unknown')}<br>"
                f"District: {data.get('district', 'Unknown')}<br>"
                f"Cascade Stage: {stage}"
            )

        # Only label early-stage nodes to prevent overlap
        labels = [
            str(n) if stage <= 1 else ""
            for n in nodes
        ]

        fig.add_trace(
            go.Scatter(
                x=x_values,
                y=y_values,
                mode="markers+text",
                text=labels,
                textposition="middle right",
                textfont=dict(size=9),
                hovertext=hover,
                hoverinfo="text",
                marker=dict(
                    size=15 if stage <= 1 else 11,
                    color=stage_colors.get(stage, "#7955A1"),
                    line=dict(width=1.5, color="white"),
                ),
                name=f"Stage {stage} ({len(nodes)} assets)",
            )
        )

    # Stage column headings
    for stage in sorted(stages):
        fig.add_annotation(
            x=stage * 3.5,
            y=max(len(nodes) for nodes in stages.values()) / 2 + 1,
            text=f"<b>STAGE {stage}</b>",
            showarrow=False,
            font=dict(size=13, color="#18324B"),
        )

    max_count = max(len(nodes) for nodes in stages.values())

    fig.update_layout(
        title=dict(
            text=(
                "Odisha Infrastructure Cascade Network"
                f"<br><sup>{len(subgraph)} displayed / "
                f"{original_count} affected assets</sup>"
            ),
            x=0.5,
            xanchor="center",
            font=dict(size=21, color="#18324B"),
        ),
        template="plotly_white",
        paper_bgcolor="white",
        plot_bgcolor="#F8FAFC",
        height=max(650, max_count * 16),
        showlegend=True,
        legend=dict(
            orientation="h",
            y=1.08,
            x=0.5,
            xanchor="center",
        ),
        hovermode="closest",
        margin=dict(l=45, r=45, t=135, b=45),
        xaxis=dict(
            showgrid=False,
            zeroline=False,
            showticklabels=False,
            range=[-1.5, max(stages) * 3.5 + 2],
        ),
        yaxis=dict(
            showgrid=False,
            zeroline=False,
            showticklabels=False,
            range=[-max_count / 2 - 2, max_count / 2 + 2],
        ),
    )

    return fig
