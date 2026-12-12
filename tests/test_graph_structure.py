import networkx as nx
import pandas as pd

from src.modules.cascade_engine import load_dependency_graph


def test_real_graph_structure():

    nodes_df = pd.read_csv(
        "data/processed/infrastructure_assets.csv"
    )

    edges_df = pd.read_csv(
        "data/processed/dependency_edges.csv"
    )

    graph = load_dependency_graph(
        nodes_df,
        edges_df
    )

    print("\nGRAPH STRUCTURE")
    print("----------------")

    print("Nodes:", graph.number_of_nodes())
    print("Edges:", graph.number_of_edges())

    print("\nSample nodes:")
    print(list(graph.nodes(data=True))[:3])

    print("\nSample edges:")
    print(list(graph.edges(data=True))[:3])

    assert graph.number_of_nodes() == len(nodes_df)
    assert graph.number_of_edges() <= len(edges_df)

    assert nx.is_directed(graph)
