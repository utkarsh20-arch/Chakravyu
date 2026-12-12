# Infrastructure Dependency Assumptions — Chakravyu (Phase 1.3)

**Module Owner:** Utkarsh (Module 1: Infrastructure Intelligence & Geospatial Exposure)  
**Downstream Consumers:** Amulya (`cascade_engine.py`), Ritika (`03_Infrastructure_Explorer.py`)

---

## 1. Epistemic Classification

All directed edges in `data/processed/dependency_edges.csv` are classified as:

> **Modeled Dependency Rule (Assumed)** — Domain-informed directed edges defined from civil infrastructure resilience heuristics rather than live utility SCADA/telemetry data.

Geographic proximity or modeled edge linkage does **not** represent verified real-time electrical load flow, pipe pressure, or fiber routing.

---

## 2. Directed Graph Convention

Every row encodes a directed edge `source_id → target_id`:
- **Meaning:** `target_id` functionally depends on `source_id`.
- **Cascade Direction:** A hypothetical disruption at `source_id` propagates forward to `target_id`.

---

## 3. Spatial Dependency Rules & Thresholds

Distances are computed between representative asset centroids in projected metric CRS **`EPSG:32645` (UTM Zone 45N)** using `scipy.spatial.cKDTree` nearest-neighbor queries:

| Upstream Source (`source_id`) | Dependent Target (`target_id`) | `dependency_type` | Max Radius | `criticality_weight` | Engineering Rationale |
|---|---|---|---|---|---|
| Power Substations/Grids | Hospitals/Healthcare | `power_supply` | 15 km | 0.95 | Primary grid feed for emergency care, ICU, and cold-chain |
| Power Substations/Grids | Water Supply Plants | `power_supply` | 15 km | 0.90 | Grid power required for high-lift water pumping and treatment |
| Power Substations/Grids | Telecom Towers | `power_supply` | 15 km | 0.85 | Grid power for base transceiver stations (beyond battery backup) |
| Power Substations/Grids | Cyclone Shelters | `power_supply` | 15 km | 0.85 | Lighting, ventilation, and emergency charging at coastal shelters |
| Water Supply Plants | Hospitals/Healthcare | `water_supply` | 15 km | 0.85 | Potable water and sanitation supply for clinical operations |
| Water Supply Plants | Cyclone Shelters | `water_supply` | 15 km | 0.80 | Drinking water and sanitation for displaced evacuees |
| Telecom Towers | Hospitals/Healthcare | `telecom_backhaul` | 25 km | 0.75 | Ambulance dispatch and inter-hospital coordination |
| Telecom Towers | Cyclone Shelters | `telecom_backhaul` | 25 km | 0.75 | Early-warning reception and relief coordination |
| Bridges | Hospitals/Healthcare | `transport_access` | 10 km | 0.80 | Arterial river/canal crossing for ambulance and supply access |
| Bridges | Cyclone Shelters | `transport_access` | 10 km | 0.85 | Evacuation corridor access across coastal waterways |
| Major Roads | Hospitals/Healthcare | `transport_access` | 5 km | 0.75 | Trunk/primary highway connectivity for emergency vehicles |
| Major Roads | Cyclone Shelters | `transport_access` | 5 km | 0.75 | Trunk/primary highway connectivity for evacuation |

---

## 4. Known Limitations

1. **Static Weights:** `criticality_weight` values are static structural priorities, not dynamic electrical impedance or capacity-flow models.
2. **OSM Completeness:** Rural telecom towers and cyclone shelters have partial coverage in OpenStreetMap; unmapped assets cannot receive or emit edges.
3. **Single Nearest-Neighbor Heuristic:** Each rule links a target asset to its single nearest upstream provider (`k = 1`) within the radius threshold, which may under-represent redundant dual-feed substations.
