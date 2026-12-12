
import networkx as nx


def create_synthetic_graph():
    """
    Create a 10-node infrastructure dependency graph.

    Edge A -> B means B depends on A.
    """

    G = nx.DiGraph()

    # Define 10 infrastructure assets
    nodes = {
        "P0": {"name": "Power Station", "category": "Energy"},
        "H1": {"name": "Hospital", "category": "Healthcare"},
        "W1": {"name": "Water Plant", "category": "Water"},
        "T1": {"name": "Telecom Tower", "category": "Telecom"},
        "SH1": {"name": "Emergency Shelter", "category": "Shelter"},
        "C1": {"name": "Communication Hub", "category": "Telecom"},
        "R1": {"name": "Water Reservoir", "category": "Water"},
        "D1": {"name": "Distribution Centre", "category": "Logistics"},
        "M1": {"name": "Medical Centre", "category": "Healthcare"},
        "U1": {"name": "Independent Facility", "category": "Other"},
    }

    # Add nodes to graph
    for node_id, attributes in nodes.items():
        G.add_node(node_id, **attributes)

    # Define directed dependency edges
    edges = [
        ("P0", "H1", 0.9),
        ("P0", "W1", 0.8),
        ("H1", "T1", 0.7),
        ("W1", "T1", 0.8),
        ("W1", "SH1", 0.9),
        ("T1", "C1", 0.7),
        ("C1", "H1", 0.6),  # Creates a cycle
        ("SH1", "R1", 0.8),
        ("R1", "D1", 0.7),
        ("T1", "M1", 0.9),
    ]

    # Add edges and weights
    for source, target, weight in edges:
        G.add_edge(
            source,
            target,
            criticality_weight=weight
        )

    return G


if __name__ == "__main__":
    graph = create_synthetic_graph()

    print("Number of nodes:", graph.number_of_nodes())
    print("Number of edges:", graph.number_of_edges())
    print("Nodes:", list(graph.nodes()))
    print("Edges:", list(graph.edges()))
