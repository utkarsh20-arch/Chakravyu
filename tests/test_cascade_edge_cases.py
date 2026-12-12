
import networkx as nx

from src.modules.cascade_engine import simulate_cascade


def test_cyclic_dependencies():
    """Ensure cycles do not cause infinite propagation."""

    G = nx.DiGraph()

    G.add_edge("A", "B", criticality_weight=0.9)
    G.add_edge("B", "C", criticality_weight=0.9)
    G.add_edge("C", "A", criticality_weight=0.9)

    result = simulate_cascade(G, ["A"])

    assert result["visited_stage"] == {
        "A": 0,
        "B": 1,
        "C": 2,
    }


def test_disconnected_infrastructure():
    """Ensure disconnected assets remain unaffected."""

    G = nx.DiGraph()

    G.add_edge("A", "B", criticality_weight=0.9)
    G.add_node("C")

    result = simulate_cascade(G, ["A"])

    assert "A" in result["visited_stage"]
    assert "B" in result["visited_stage"]
    assert "C" not in result["visited_stage"]


def test_multiple_initial_failures():
    """Ensure multiple seed failures propagate correctly."""

    G = nx.DiGraph()

    G.add_edge("A", "C", criticality_weight=0.9)
    G.add_edge("B", "D", criticality_weight=0.9)
    G.add_edge("C", "E", criticality_weight=0.9)

    result = simulate_cascade(G, ["A", "B"])

    assert result["summary_metrics"]["initial_failures"] == 2

    assert result["visited_stage"]["A"] == 0
    assert result["visited_stage"]["B"] == 0
    assert result["visited_stage"]["C"] == 1
    assert result["visited_stage"]["D"] == 1
    assert result["visited_stage"]["E"] == 2


def test_criticality_threshold():
    """Ensure dependencies below the threshold are excluded."""

    G = nx.DiGraph()

    G.add_edge("A", "B", criticality_weight=0.9)
    G.add_edge("A", "C", criticality_weight=0.4)

    result = simulate_cascade(
        G,
        ["A"],
        min_weight=0.7
    )

    assert "B" in result["visited_stage"]
    assert "C" not in result["visited_stage"]


def test_empty_seed_nodes():
    G = nx.DiGraph()
    G.add_edge("A", "B")

    import pytest

    with pytest.raises(ValueError, match="At least one seed node"):
        simulate_cascade(G, [])


def test_negative_max_stages():
    G = nx.DiGraph()
    G.add_edge("A", "B")

    import pytest

    with pytest.raises(ValueError, match="max_stages cannot be negative"):
        simulate_cascade(G, ["A"], max_stages=-1)


def test_negative_min_weight():
    G = nx.DiGraph()
    G.add_edge("A", "B")

    import pytest

    with pytest.raises(ValueError, match="min_weight cannot be negative"):
        simulate_cascade(G, ["A"], min_weight=-0.1)


def test_nonexistent_seed_node():
    G = nx.DiGraph()
    G.add_edge("A", "B")

    import pytest

    with pytest.raises(ValueError, match="Seed node not found"):
        simulate_cascade(G, ["X"])

