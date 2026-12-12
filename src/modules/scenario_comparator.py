
import pandas as pd

from src.modules.cascade_engine import simulate_cascade


def compare_scenarios(
    G,
    scenario_a_seeds,
    scenario_b_seeds,
    max_stages=5,
    min_weight=0.0,
):
    """
    Compare two infrastructure disruption scenarios.

    Returns:
        scenario_a: Scenario A cascade results
        scenario_b: Scenario B cascade results
        comparison_df: Summary metric comparison
        sector_df: Sector-wise direct and indirect impact comparison
    """

    # 1. Run Scenario A
    result_a = simulate_cascade(
        G,
        seed_nodes=scenario_a_seeds,
        max_stages=max_stages,
        min_weight=min_weight,
    )

    # 2. Run Scenario B
    result_b = simulate_cascade(
        G,
        seed_nodes=scenario_b_seeds,
        max_stages=max_stages,
        min_weight=min_weight,
    )

    # 3. Extract summary metrics
    metrics_a = result_a["summary_metrics"]
    metrics_b = result_b["summary_metrics"]

    metric_names = [
        "total_affected",
        "initial_failures",
        "direct_impacts",
        "indirect_impacts",
        "max_cascade_depth",
    ]

    comparison_data = []

    for metric in metric_names:
        value_a = metrics_a[metric]
        value_b = metrics_b[metric]

        comparison_data.append({
            "metric": metric,
            "scenario_a": value_a,
            "scenario_b": value_b,
            "delta_b_minus_a": value_b - value_a,
        })

    comparison_df = pd.DataFrame(comparison_data)

    # 4. Calculate sector-wise direct and indirect impacts
    def get_sector_impacts(result):
        sector_counts = {}

        for node, stage in result["visited_stage"].items():

            # Exclude initial failures
            if stage == 0:
                continue

            category = G.nodes[node].get("category", "Unknown")

            if category not in sector_counts:
                sector_counts[category] = {
                    "direct": 0,
                    "indirect": 0
                }

            if stage == 1:
                sector_counts[category]["direct"] += 1
            elif stage >= 2:
                sector_counts[category]["indirect"] += 1

        return sector_counts

    sectors_a = get_sector_impacts(result_a)
    sectors_b = get_sector_impacts(result_b)

    all_sectors = sorted(set(sectors_a) | set(sectors_b))

    sector_data = []

    for sector in all_sectors:
        direct_a = sectors_a.get(sector, {}).get("direct", 0)
        indirect_a = sectors_a.get(sector, {}).get("indirect", 0)

        direct_b = sectors_b.get(sector, {}).get("direct", 0)
        indirect_b = sectors_b.get(sector, {}).get("indirect", 0)

        sector_data.append({
            "sector": sector,
            "scenario_a_direct": direct_a,
            "scenario_a_indirect": indirect_a,
            "scenario_b_direct": direct_b,
            "scenario_b_indirect": indirect_b,
            "direct_delta_b_minus_a": direct_b - direct_a,
            "indirect_delta_b_minus_a": indirect_b - indirect_a,
        })

    sector_df = pd.DataFrame(sector_data)

    # 5. Return comparison results
    return {
        "scenario_a": result_a,
        "scenario_b": result_b,
        "comparison_df": comparison_df,
        "sector_df": sector_df,
    }
