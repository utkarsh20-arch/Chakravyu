
import pandas as pd

from src.modules.cascade_engine import (
    load_dependency_graph,
    simulate_cascade,
)


def test_real_infrastructure_cascade():

    # Step 1: Load actual Odisha infrastructure data
    nodes_df = pd.read_csv(
        "data/processed/infrastructure_assets.csv"
    )

    edges_df = pd.read_csv(
        "data/processed/dependency_edges.csv"
    )

    # Step 2: Validate infrastructure identifiers
    asset_ids = set(nodes_df["asset_id"])

    assert nodes_df["asset_id"].is_unique

    missing_sources = (
        set(edges_df["source_id"]) - asset_ids
    )

    missing_targets = (
        set(edges_df["target_id"]) - asset_ids
    )

    assert not missing_sources, (
        f"Unknown source assets: {missing_sources}"
    )

    assert not missing_targets, (
        f"Unknown target assets: {missing_targets}"
    )

    # Step 3: Build the real dependency graph
    graph = load_dependency_graph(
        nodes_df,
        edges_df
    )

    assert graph.number_of_nodes() == len(nodes_df)

    # Step 4: Select an actual dependency provider
    seed_node = edges_df.iloc[0]["source_id"]

    # Step 5: Simulate infrastructure failure
    result = simulate_cascade(
        graph,
        seed_nodes=[seed_node],
        max_stages=5,
        min_weight=0.0
    )

    # Step 6: Validate results
    assert seed_node in result["visited_stage"]

    assert result["summary_metrics"]["initial_failures"] == 1

    assert (
        result["summary_metrics"]["total_affected"] >= 1
    )

    print("\nREAL INFRASTRUCTURE CASCADE RESULTS")
    print("-----------------------------------")

    print("Initial failure:", seed_node)

    print("Summary metrics:")
    print(result["summary_metrics"])

    print("\nStage breakdown:")

    for stage, assets in result["stage_breakdown"].items():
        print(f"Stage {stage}: {assets}")

    print("\nImpact paths:")
    for asset, path in result["impact_paths"].items():
        print(asset, ":", " -> ".join(path))
