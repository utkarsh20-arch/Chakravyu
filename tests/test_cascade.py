
import pytest

from src.modules.cascade_engine import simulate_cascade
from fixtures.synthetic_network import create_synthetic_graph


@pytest.fixture
def graph():
    """Create a fresh synthetic graph for each test."""
    return create_synthetic_graph()


def test_graph_contains_10_nodes(graph):
    assert graph.number_of_nodes() == 10


def test_graph_contains_dependencies(graph):
    assert graph.number_of_edges() == 10


def test_stage_wise_cascade(graph):
    result = simulate_cascade(
        graph,
        seed_nodes=["P0"],
        max_stages=5
    )

    expected = {
        0: ["P0"],
        1: ["H1", "W1"],
        2: ["T1", "SH1"],
        3: ["C1", "M1", "R1"],
        4: ["D1"],
    }

    assert result["stage_breakdown"] == expected


def test_direct_impacts(graph):
    result = simulate_cascade(graph, ["P0"])

    assert set(result["direct_impacts"]) == {"H1", "W1"}


def test_indirect_impacts(graph):
    result = simulate_cascade(graph, ["P0"])

    expected = {"T1", "SH1", "C1", "M1", "R1", "D1"}

    assert set(result["indirect_impacts"]) == expected


def test_cycle_does_not_repeat_nodes(graph):
    result = simulate_cascade(graph, ["P0"])

    assert len(result["visited_stage"]) == len(
        set(result["visited_stage"])
    )

    assert result["visited_stage"]["H1"] == 1


def test_disconnected_node_is_unaffected(graph):
    result = simulate_cascade(graph, ["P0"])

    assert "U1" not in result["visited_stage"]


def test_multiple_seed_nodes(graph):
    result = simulate_cascade(graph, ["P0", "U1"])

    assert result["visited_stage"]["P0"] == 0
    assert result["visited_stage"]["U1"] == 0


def test_minimum_weight_threshold(graph):
    result = simulate_cascade(
        graph,
        seed_nodes=["P0"],
        min_weight=0.85
    )

    assert set(result["visited_stage"]) == {"P0", "H1"}


def test_maximum_stage_limit(graph):
    result = simulate_cascade(
        graph,
        seed_nodes=["P0"],
        max_stages=2
    )

    assert max(result["visited_stage"].values()) == 2


def test_summary_metrics(graph):
    result = simulate_cascade(graph, ["P0"])

    metrics = result["summary_metrics"]

    assert metrics["initial_failures"] == 1
    assert metrics["direct_impacts"] == 2
    assert metrics["indirect_impacts"] == 6
    assert metrics["total_affected"] == 9
    assert metrics["max_cascade_depth"] == 4
