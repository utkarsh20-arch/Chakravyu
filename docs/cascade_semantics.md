

# Chakravyu – Cascade Semantics and Methodology

**Module Owner:** Amulya  
**Module:** Infrastructure Dependency Graph & Cascade Simulation  
**Phase:** 4.1 – Cascade Semantics Research, Synthetic Graph & Manual Verification

---

## 1. Purpose

This document defines the formal graph semantics, cascade
propagation rules, assumptions, and manual verification
methodology used in the Chakravyu infrastructure cascade
simulation module.

The objective is to represent infrastructure dependencies
as a directed graph and simulate how a hypothetical failure
in one or more infrastructure assets may propagate to
downstream dependent assets.

The simulation provides a transparent, deterministic way
to examine infrastructure interdependencies and cascading
disruption under explicitly assumed dependency rules.

It is an illustrative simulation and does not predict
actual real-world infrastructure failures.

---

## 2. Graph Representation

Chakravyu represents infrastructure interdependencies
using a directed graph.

The graph is defined as:

G = (V, E)

Where:

- V represents the set of infrastructure nodes.
- E represents the set of directed dependency edges.

Each node represents an infrastructure asset, such as
a power station, hospital, water plant, or telecom tower.

Each directed edge represents a dependency relationship
between two infrastructure assets.

### 2.1 Edge Orientation Convention

The project's edge orientation convention is:

A -> B

This means infrastructure asset B functionally depends
on infrastructure asset A.

Therefore, if A experiences a hypothetical disruption,
the disruption may propagate forward to B.

For example:

Power Station -> Hospital

This represents the dependency of the hospital on the
power station.

The graph uses NetworkX DiGraph to preserve the direction
of these dependencies.

### 2.2 Node Attributes

Each infrastructure node can contain the following
attributes:

| Attribute | Description |
|---|---|
| node_id | Unique infrastructure identifier |
| name | Infrastructure asset name |
| category | Infrastructure sector |
| district | District associated with the asset |
| exposure_tier | Exposure classification |

These attributes provide descriptive information about
the infrastructure network.

### 2.3 Edge Attributes

Each dependency edge can contain:

| Attribute | Description |
|---|---|
| dependency_type | Type of infrastructure dependency |
| criticality_weight | Importance score assigned to the dependency |

The criticality_weight is used to determine whether
a dependency edge meets the selected minimum threshold.

---

## 3. Synthetic Benchmark Network

A synthetic benchmark graph is constructed before
integrating the actual infrastructure dependency data.

The purpose is to validate graph traversal, stage
numbering, cycle handling, and stopping conditions
in a controlled environment.

The benchmark contains exactly 10 infrastructure nodes.

### 3.1 Synthetic Node Inventory

| Node ID | Infrastructure Asset | Category |
|---|---|---|
| P0 | Power Station | Energy |
| H1 | Hospital | Healthcare |
| W1 | Water Plant | Water |
| T1 | Telecom Tower | Telecom |
| SH1 | Emergency Shelter | Shelter |
| C1 | Communication Hub | Telecom |
| R1 | Water Reservoir | Water |
| D1 | Distribution Centre | Logistics |
| M1 | Medical Centre | Healthcare |
| U1 | Independent Facility | Other |

### 3.2 Dependency Edges

The benchmark graph contains the following directed edges:

| Source | Target | Criticality Weight |
|---|---|---:|
| P0 | H1 | 0.9 |
| P0 | W1 | 0.8 |
| H1 | T1 | 0.7 |
| W1 | T1 | 0.8 |
| W1 | SH1 | 0.9 |
| T1 | C1 | 0.7 |
| C1 | H1 | 0.6 |
| SH1 | R1 | 0.8 |
| R1 | D1 | 0.7 |
| T1 | M1 | 0.9 |

Total nodes: 10

Total directed edges: 10

The graph includes:

- Linear dependency chains.
- Branching dependencies.
- Converging dependency paths.
- A controlled feedback loop.
- An isolated infrastructure node.

### 3.3 Graph Structures

**Linear chain**

SH1 -> R1 -> D1

This represents a sequence of downstream dependencies.

**Branching fan-out**

P0 -> H1  
P0 -> W1

A single upstream infrastructure asset has multiple
direct dependents.

**Converging dependencies**

H1 -> T1  
W1 -> T1

Two different upstream assets connect to the same
downstream asset.

T1 must only be counted once during cascade propagation.

**Controlled feedback loop**

H1 -> T1 -> C1 -> H1

This represents a circular dependency relationship
used to test cycle handling.

**Disconnected component**

U1 has no incoming or outgoing dependency edges.

It should remain unaffected when P0 is selected
as the initial failed asset.

---

## 4. Cascade Propagation Semantics

Cascade propagation uses Breadth-First Search (BFS).

BFS explores the directed graph level by level,
starting from the selected initial failure nodes.

The implementation uses:

- NetworkX DiGraph for dependency representation.
- Python deque for queue-based traversal.
- A visited_stage dictionary for node tracking.
- Edge criticality weights for threshold filtering.

### 4.1 Stage Definitions

**Stage 0 – Initial Failure**

Contains the hypothetical user-selected seed nodes.

These are the initial infrastructure assets assumed
to have failed.

**Stage 1 – Direct Impact**

Contains immediate downstream dependents of
the Stage 0 nodes.

Only eligible and previously unvisited nodes
are included.

**Stage 2 and Beyond – Indirect Impact**

Contains unvisited downstream dependents of
the previous cascade stage.

Propagation continues until no more eligible nodes
are available or the maximum stage limit is reached.

### 4.2 BFS Traversal Procedure

1. Validate the selected seed nodes.
2. Initialize the visited_stage dictionary.
3. Assign Stage 0 to all initial seed nodes.
4. Insert the seed nodes into a FIFO queue.
5. Remove the next node from the queue.
6. Examine its outgoing neighbors.
7. Check the dependency weight against min_weight.
8. Ignore already visited nodes.
9. Assign the next stage to newly discovered nodes.
10. Add newly discovered nodes to the queue.
11. Continue until the queue is empty or the stage
    limit prevents further propagation.

### 4.3 Cycle and Visited-Node Management

A directed graph may contain circular dependency paths.

For example:

H1 -> T1 -> C1 -> H1

The simulation maintains a visited_stage dictionary.

When a node is discovered for the first time, its
earliest reachable stage is recorded.

If the same node is encountered again, it is not
processed again.

This prevents repeated traversal and ensures that
the algorithm terminates on cyclic graphs.

### 4.4 Multiple Initial Failures

The engine supports multiple hypothetical seed nodes.

All selected seeds are assigned Stage 0 before
propagation begins.

A node reachable from multiple seeds is counted
only once and assigned its earliest reachable stage.

---

## 5. Manual Verification Truth Table

The following truth table uses P0 (Power Station)
as the single initial failure.

The graph is traversed using the directed edge
orientation and a minimum weight threshold of 0.0.

### 5.1 Expected Stage-Wise Results

| Stage | Affected Nodes | Description |
|---|---|---|
| Stage 0 | P0 | Initial failure |
| Stage 1 | H1, W1 | Direct impacts |
| Stage 2 | T1, SH1 | Indirect impacts |
| Stage 3 | C1, M1, R1 | Further indirect impacts |
| Stage 4 | D1 | Final downstream impact |

U1 remains unaffected because it is disconnected
from the dependency network.

### 5.2 Stage-Wise Impact Counts

| Stage | Number of Nodes |
|---|---:|
| Stage 0 | 1 |
| Stage 1 | 2 |
| Stage 2 | 2 |
| Stage 3 | 3 |
| Stage 4 | 1 |
| Total | 9 |

Therefore:

- Initial failures = 1
- Direct impacts = 2
- Indirect impacts = 6
- Total affected assets = 9
- Maximum cascade depth = 4

The total affected count includes the initial seed nodes.

### 5.3 Manual Path Verification

Examples of shortest impact paths from P0:

| Affected Node | Shortest Impact Path |
|---|---|
| H1 | P0 -> H1 |
| W1 | P0 -> W1 |
| T1 | P0 -> H1 -> T1 |
| SH1 | P0 -> W1 -> SH1 |
| C1 | P0 -> H1 -> T1 -> C1 |
| M1 | P0 -> H1 -> T1 -> M1 |
| R1 | P0 -> W1 -> SH1 -> R1 |
| D1 | P0 -> W1 -> SH1 -> R1 -> D1 |

T1 is reachable through both H1 and W1.
The path shown is one shortest path; ties may depend
on the order in which neighbors are processed.

---

## 6. Edge Weight Threshold Semantics

The cascade engine accepts a min_weight parameter.

An edge is eligible for propagation when:

criticality_weight >= min_weight

For example:

- Edge weight = 0.9
- Minimum threshold = 0.85

The edge is included.

If:

- Edge weight = 0.8
- Minimum threshold = 0.85

The edge is excluded.

The threshold provides a configurable way to restrict
propagation to dependencies meeting a selected
criticality level.

The weight is an importance score, not a statistical
probability of failure.

---

## 7. Shortest Impact Path Tracking

The engine records a shortest dependency path from
an initial seed node to each affected downstream node.

Paths are measured by the number of dependency edges
traversed, rather than geographic distance.

Because BFS explores nodes in increasing hop distance,
the first discovered path to a node is a shortest
unweighted path.

For multiple seed nodes, the recorded path starts
from one of the nearest reachable seeds.

If multiple shortest paths exist, one path is retained.

---

## 8. Stopping Conditions

Cascade propagation stops when:

1. The queue becomes empty.
2. No additional eligible downstream nodes remain.
3. The configured maximum cascade stage is reached.

The max_stages parameter controls the deepest stage
that can be included in the simulation.

For example, max_stages = 2 permits Stage 0,
Stage 1, and Stage 2.

Nodes beyond Stage 2 are not processed.

---

## 9. Simulation Output

The simulation engine returns a structured result
dictionary containing:

| Output | Description |
|---|---|
| stage_breakdown | Nodes grouped by propagation stage |
| direct_impacts | Nodes affected at Stage 1 |
| indirect_impacts | Nodes affected at Stage 2 and beyond |
| impact_paths | Shortest recorded dependency paths |
| summary_metrics | Aggregate cascade statistics |
| visited_stage | Earliest discovered stage for each node |

Summary metrics include:

- Total affected assets.
- Number of direct impacts.
- Number of indirect impacts.
- Number of initial failures.
- Maximum cascade depth.

---

## 10. Assumptions and Limitations

The cascade simulation uses explicit simplifying
assumptions.

1. Dependency edges represent assumed functional
   relationships between infrastructure assets.

2. A disruption can propagate along an eligible
   directed dependency edge.

3. Edge weights are treated as criticality scores
   and filtered using a minimum threshold.

4. A node is counted only once, at its earliest
   reachable cascade stage.

5. Propagation is deterministic for a fixed graph,
   seed set, threshold, and traversal ordering.

6. The model does not simulate physical damage,
   electrical load flow, water pressure, recovery time,
   or dynamic infrastructure operating conditions.

7. The synthetic benchmark is illustrative and is
   not a representation of actual infrastructure.

8. Actual results depend on the quality and correctness
   of the dependency data supplied to the graph engine.

9. A dependency edge passing the threshold indicates
   assumed propagation under the model rules, not
   a guaranteed real-world service failure.

Therefore, the results should be interpreted as
illustrative dependency-based disruption scenarios,
not probabilistic forecasts or verified physical
failure predictions.

---

## 11. Validation Strategy

The synthetic benchmark truth table is used as the
expected reference for unit testing the cascade engine.

The following behaviors must be validated:

- Correct number of synthetic nodes and edges.
- Correct Stage 0 seed identification.
- Correct direct and indirect impacts.
- Correct stage-wise propagation.
- Correct handling of converging paths.
- No infinite loops in cyclic graphs.
- Disconnected nodes remain unaffected.
- Multiple seed nodes are supported.
- Minimum edge-weight threshold is respected.
- Maximum cascade stage is respected.
- Summary counts are consistent.

The automated tests are maintained in:

tests/test_cascade.py

Tests are executed using:

python -m pytest tests/test_cascade.py -v

---

## 12. Conclusion

This document establishes the formal methodology
for Chakravyu's infrastructure dependency and
cascade simulation module.

The synthetic NetworkX benchmark provides a controlled
environment for validating directed graph semantics,
BFS stage propagation, cycle prevention, shortest
impact paths, and stopping conditions.

Once the synthetic benchmark has been validated,
the same graph construction and propagation methodology
can be applied to the validated infrastructure asset
and dependency tables supplied by the data engineering
module.

The resulting simulation engine provides structured
cascade results for scenario comparison and downstream
integration into Chakravyu's Streamlit application.

---

**Document Owner:** Amulya  
**Module:** Infrastructure Dependency Graph & Cascade Simulation  
**Project:** Chakravyu
