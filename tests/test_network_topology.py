
import pandas as pd
import networkx as nx

from src.modules.cascade_engine import load_dependency_graph


def test_network_topology():

    nodes_df = pd.read_csv(
        "data/processed/infrastructure_assets.csv"
    )

    edges_df = pd.read_csv(
        "data/processed/dependency_edges.csv"
    )

    G = load_dependency_graph(nodes_df, edges_df)

    # Calculate node connectivity
    in_degrees = dict(G.in_degree())
    out_degrees = dict(G.out_degree())

    isolated = list(nx.isolates(G))

    providers = [
        node for node, degree in out_degrees.items()
        if degree > 0
    ]

    dependent_assets = [
        node for node, degree in in_degrees.items()
        if degree > 0
    ]

    print("\nNETWORK TOPOLOGY ANALYSIS")
    print("-------------------------")

    print("Total assets:", G.number_of_nodes())
    print("Total dependencies:", G.number_of_edges())

    print("Isolated assets:", len(isolated))
    print("Dependency providers:", len(providers))
    print("Assets depending on others:", len(dependent_assets))

    print("\nTop 10 dependency providers:")

    top_providers = sorted(
        out_degrees.items(),
        key=lambda x: x[1],
        reverse=True
    )[:10]

    for node, degree in top_providers:
        print(node, degree)

    print("\nTop 10 dependent assets:")

    top_dependents = sorted(
        in_degrees.items(),
        key=lambda x: x[1],
        reverse=True
    )[:10]

    for node, degree in top_dependents:
        print(node, degree)
