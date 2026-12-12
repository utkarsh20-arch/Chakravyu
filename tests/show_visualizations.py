
import pandas as pd

from src.modules.cascade_engine import load_dependency_graph
from src.modules.scenario_comparator import compare_scenarios
from src.modules.cascade_api import (
    plot_stage_propagation,
    plot_sector_impact,
    plot_dependency_network,
)


# 1. Load real Odisha infrastructure data
nodes_df = pd.read_csv(
    "data/processed/infrastructure_assets.csv"
)

edges_df = pd.read_csv("dependency_edges.csv")


# 2. Build the real infrastructure network
G = load_dependency_graph(nodes_df, edges_df)

print("Total infrastructure assets:", G.number_of_nodes())
print("Total dependency connections:", G.number_of_edges())


# 3. Select two real assets that provide dependencies
candidate_seeds = sorted(
    [node for node in G.nodes if G.out_degree(node) > 0],
    key=lambda node: G.out_degree(node),
    reverse=True,
)

if not candidate_seeds:
    raise ValueError("No infrastructure assets with outgoing dependencies found.")

seed_a = "POWR_0011"
seed_b = "POWR_0147"

print("Scenario A: POWR_0011 — Cuttack")
print("Scenario B: POWR_0147 — Cuttack")




# 4. Compare real disruption scenarios
results = compare_scenarios(
    G,
    scenario_a_seeds=[seed_a],
    scenario_b_seeds=[seed_b],
    max_stages=5,
)


# 5. Display all three visualizations
plot_stage_propagation(results).show()

plot_sector_impact(results).show()

plot_dependency_network(
    G,
    results["scenario_a"],
).show()
