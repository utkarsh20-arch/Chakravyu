

from collections import deque

import networkx as nx



def load_dependency_graph(
    nodes_df,
    edges_df,
    node_id_col="asset_id",
    source_col="source_id",
    target_col="target_id",
):
    """
    Build a directed infrastructure dependency graph.

    Edge A -> B means infrastructure B depends on A.
    """

    G = nx.DiGraph()

    # Add infrastructure assets as graph nodes
    for _, row in nodes_df.iterrows():

        node_id = row[node_id_col]

        G.add_node(
            node_id,
            name=row.get("asset_name", str(node_id)),
            category=row.get("category", "Unknown"),
            district=row.get("district", "Unknown"),
            capacity_tier=row.get("capacity_tier", "Unknown"),
            latitude=row.get("latitude"),
            longitude=row.get("longitude"),
        )

    # Add infrastructure dependencies as directed edges
    for _, row in edges_df.iterrows():

        source = row[source_col]
        target = row[target_col]

        G.add_edge(
            source,
            target,
            dependency_type=row.get("dependency_type", "Unknown"),
            criticality_weight=float(
                row.get("criticality_weight", 1.0)
            ),
            distance_km=float(row.get("distance_km", 0.0)),
        )

    return G 

    # Add infrastructure nodes
    for _, row in nodes_df.iterrows():
        node_id = row[node_id_col]

        G.add_node(
            node_id,
            name=row.get("name", str(node_id)),
            category=row.get("category", "Unknown"),
            district=row.get("district", "Unknown"),
            exposure_tier=row.get("exposure_tier", "Unknown"),
        )

    # Add dependency edges
    for _, row in edges_df.iterrows():
        source = row[source_col]
        target = row[target_col]

        G.add_edge(
            source,
            target,
            dependency_type=row.get("dependency_type", "Unknown"),
            criticality_weight=float(
                row.get("criticality_weight", 1.0)
            ),
        )

    return G


def simulate_cascade(
    G,
    seed_nodes,
    max_stages=5,
    min_weight=0.0,
):
    """
    Simulate infrastructure disruption using BFS.

    Stage 0: Initial failed assets
    Stage 1: Direct impacts
    Stage 2+: Indirect impacts
    """

    if max_stages < 0:
        raise ValueError("max_stages cannot be negative.")

    if min_weight < 0:
        raise ValueError("min_weight cannot be negative.")

    if not seed_nodes:
        raise ValueError("At least one seed node is required.")

    seed_nodes = list(dict.fromkeys(seed_nodes))

    # Validate seed nodes
    for node in seed_nodes:
        if node not in G:
            raise ValueError(f"Seed node not found: {node}")

    # Track the earliest stage at which each node is reached
    visited_stage = {}

    # Track shortest impact paths
    parents = {}

    queue = deque()

    # Stage 0: Initial failures
    for node in seed_nodes:
        visited_stage[node] = 0
        parents[node] = None
        queue.append(node)

    # Breadth-first cascade propagation
    while queue:
        current = queue.popleft()
        current_stage = visited_stage[current]

        if current_stage >= max_stages:
            continue

        for neighbor in G.successors(current):

            weight = G[current][neighbor].get(
                "criticality_weight", 1.0
            )

            if weight < min_weight:
                continue

            if neighbor in visited_stage:
                continue

            visited_stage[neighbor] = current_stage + 1
            parents[neighbor] = current
            queue.append(neighbor)

    # Group affected assets by stage
    stage_breakdown = {}

    for node, stage in visited_stage.items():
        stage_breakdown.setdefault(stage, []).append(node)

    # Separate direct and indirect impacts
    direct_impacts = stage_breakdown.get(1, [])

    indirect_impacts = [
        node
        for stage, nodes in stage_breakdown.items()
        if stage >= 2
        for node in nodes
    ]

    # Reconstruct shortest impact paths
    impact_paths = {}

    for node in visited_stage:
        path = []
        current = node

        while current is not None:
            path.append(current)
            current = parents[current]

        impact_paths[node] = list(reversed(path))

    # Calculate summary metrics
    summary_metrics = {
        "total_affected": len(visited_stage),
        "direct_impacts": len(direct_impacts),
        "indirect_impacts": len(indirect_impacts),
        "initial_failures": len(seed_nodes),
        "max_cascade_depth": max(visited_stage.values()),
    }

    return {
        "stage_breakdown": stage_breakdown,
        "direct_impacts": direct_impacts,
        "indirect_impacts": indirect_impacts,
        "impact_paths": impact_paths,
        "summary_metrics": summary_metrics,
        "visited_stage": visited_stage,
    }
