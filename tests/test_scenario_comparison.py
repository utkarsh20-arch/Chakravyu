
import networkx as nx

from src.modules.scenario_comparator import compare_scenarios


def create_test_graph():
    G = nx.DiGraph()

    G.add_node("POWER_01", category="Power")
    G.add_node("HOSP_01", category="Hospitals")
    G.add_node("HOSP_02", category="Hospitals")
    G.add_node("WATER_01", category="Water")

    G.add_edge(
        "POWER_01", "HOSP_01",
        criticality_weight=0.95
    )
    G.add_edge(
        "POWER_01", "HOSP_02",
        criticality_weight=0.90
    )
    G.add_edge(
        "HOSP_01", "WATER_01",
        criticality_weight=0.80
    )

    return G


def test_identical_scenarios_have_zero_delta():

    G = create_test_graph()

    result = compare_scenarios(
        G,
        ["POWER_01"],
        ["POWER_01"]
    )

    df = result["comparison_df"]

    assert all(df["delta_b_minus_a"] == 0)


def test_scenario_b_has_more_impacts():

    G = create_test_graph()

    result = compare_scenarios(
        G,
        ["HOSP_01"],
        ["POWER_01"]
    )

    df = result["comparison_df"]

    total_delta = df.loc[
        df["metric"] == "total_affected",
        "delta_b_minus_a"
    ].iloc[0]

    assert total_delta > 0


def test_summary_count_conservation():

    G = create_test_graph()

    result = compare_scenarios(
        G,
        ["POWER_01"],
        ["HOSP_01"]
    )

    for scenario in ["scenario_a", "scenario_b"]:

        metrics = result[scenario]["summary_metrics"]

        assert metrics["total_affected"] == (
            metrics["initial_failures"]
            + metrics["direct_impacts"]
            + metrics["indirect_impacts"]
        )


def test_sector_impacts_separate_direct_and_indirect():
    G = create_test_graph()

    result = compare_scenarios(
        G,
        scenario_a_seeds=["POWER_01"],
        scenario_b_seeds=["POWER_01"],
    )

    sector_df = result["sector_df"]

    # Hospital is directly affected by Power
    hospital = sector_df[sector_df["sector"] == "Hospitals"].iloc[0]

    assert hospital["scenario_a_direct"] == 2
    assert hospital["scenario_a_indirect"] == 0

    # Water is indirectly affected through the hospital
    water = sector_df[sector_df["sector"] == "Water"].iloc[0]

    assert water["scenario_a_direct"] == 0
    assert water["scenario_a_indirect"] == 1
import networkx as nx

from src.modules.scenario_comparator import compare_scenarios
from src.modules.cascade_api import plot_stage_propagation
if __name__ == "__main__":
    G = create_test_graph()

    comparison_results = compare_scenarios(
        G,
        scenario_a_seeds=["POWER_01"],
        scenario_b_seeds=["HOSP_01"],
    )

    fig = plot_stage_propagation(comparison_results)

    fig.show()