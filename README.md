# 🌀 Chakravyu — Disaster & Grid Resilience Platform

**HackOdisha (NIT Rourkela) | Track: Open Innovation**

**Chakravyu** is an integrated geospatial, hydrometeorological, and infrastructure resilience decision-support platform built for **Odisha coastal preparedness** and academic evaluation. It synthesizes historical rainfall anomalies, multi-basin tropical cyclone best-track analytics, geospatial infrastructure exposure, and deterministic cascading disruption simulations into a unified interactive Streamlit web application.

---

## 🎯 Core Capabilities

1. **Multi-Basin Cyclone & Hurricane Intelligence**
   - Processes official NOAA **IBTrACS** best-track records across a curated cohort of Bay of Bengal cyclones (e.g., Fani, Amphan, Yaas, Dana), broader Indian Ocean cyclones, and North Atlantic hurricanes.
   - Computes Haversine step displacements, translational speeds, central sea-level pressure lifecycles, and landfall timing.
2. **Quantitative Rainfall & Anomaly Analytics**
   - Cleans and standardizes district-level precipitation time series for Odisha districts.
   - Identifies extreme rainfall anomalies using parametric Z-scores, Interquartile Range (IQR) thresholds, empirical percentiles, and rolling-window multivariate checks, cross-referenced with cyclone passage windows.
3. **Geospatial Infrastructure Exposure Mapping**
   - Unifies 7 critical infrastructure categories (Hospitals, Power Substations, Telecom Towers, Water Supply Plants, Cyclone Shelters, Major Roads, and Bridges).
   - Computes metric distances (UTM Zone 45N / `EPSG:32645`), multi-ring proximity buffers (`25 km`, `50 km`, `100 km`), and district rainfall anomaly joins.
4. **Directed Graph Cascade Simulation & Pre-Impact Triage**
   - Models inter-asset functional dependencies as a `NetworkX DiGraph`.
   - Executes deterministic, stage-wise BFS disruption propagation from user-selected hypothetical seed nodes, with cycle guarding, shortest impact paths, and side-by-side scenario comparisons.

---

## 🏗️ Five-Layer System Architecture

1. **Layer 1 — Data Sources:** Rainfall CSVs, NOAA IBTrACS, OpenStreetMap / Government facility extracts, Administrative Boundary GeoJSONs.
2. **Layer 2 — Data Preparation & Validation:** Standardized timestamps (UTC / ISO-8601), `EPSG:4326` coordinates, and canonical district keys.
3. **Layer 3 — Analytical Modules:** Domain-specific cleaned datasets (`data/processed/`) and statistical/geospatial engines.
4. **Layer 4 — Cascade Simulation Engine:** `NetworkX` directed graph ingestion, stage-wise propagation, and scenario comparison APIs.
5. **Layer 5 — Streamlit Web Application:** Six-page interactive dashboard powered by Plotly and Folium.

---

## 👥 Team & Module Ownership

| Member | Module | Core Responsibilities |
|--------|--------|-----------------------|
| **Utkarsh** | Infrastructure Intelligence & Geospatial Exposure | Asset cleaning & normalization (`infra_cleaner.py`), cyclone/rainfall proximity buffers (`spatial_exposure.py`), dependency edge generation (`dependency_builder.py`) |
| **Daksh** | Rainfall Intelligence & Weather Analytics | Rainfall data cleaning (`rainfall_cleaner.py`), Z-score/IQR/IsolationForest anomalies (`rainfall_analytics.py`), Plotly rainfall API (`rainfall_api.py`) |
| **Sarthak** | Global Cyclone & Hurricane Intelligence | NOAA IBTrACS curation (`cyclone_loader.py`), Haversine kinematics & multi-basin metrics (`cyclone_analytics.py`), Plotly/Folium cyclone API (`cyclone_api.py`) |
| **Amulya** | Infrastructure Dependency Graph & Cascade Simulation | Synthetic graph benchmark, NetworkX BFS cascade propagation (`cascade_engine.py`), scenario comparison & network charts (`cascade_api.py`) |
| **Ritika** | Website, UI/UX, Frontend & App Integration | 6-page Streamlit app (`app.py`, `pages/`), reusable UI components & CSS (`src/ui/`), end-to-end `AppTest` integration, Streamlit Community Cloud deployment |

---

## 📁 Repository Structure

```text
chakravyu/
├── app.py                              # Main Streamlit entry point & Overview page
├── pages/                              # Multipage Streamlit views
│   ├── 01_Rainfall_Intelligence.py
│   ├── 02_Cyclone_Hurricane_Explorer.py
│   ├── 03_Infrastructure_Explorer.py
│   ├── 04_Cascade_Simulator.py
│   └── 05_Methodology_Limitations.py
├── data/
│   ├── raw/                            # Git-ignored raw downloads (IBTrACS, OSM, rainfall CSVs)
│   └── processed/                      # Schema-validated handoff datasets (CSV, GeoJSON, Parquet)
├── src/
│   ├── modules/                        # Backend domain modules & APIs
│   └── ui/                             # Reusable UI components & custom CSS
├── tests/                              # Automated Pytest verification suite
│   └── fixtures/                       # Synthetic graphs & deterministic fixtures
├── docs/                               # Data dictionaries, dependency assumptions, demo script
├── requirements.txt                    # Pinned Python dependencies
└── README.md
```

---

## ⚙️ Local Setup & Testing

```bash
# 1. Clone the repository
git clone https://github.com/<YOUR-USERNAME>/chakravyu.git
cd chakravyu

# 2. Create and activate a virtual environment (recommended)
python -m venv venv
# Windows:
venv\Scripts\activate
# macOS/Linux:
# source venv/bin/activate

# 3. Install dependencies
pip install -r requirements.txt

# 4. Run the test suite before pushing changes
pytest -v

# 5. Launch the Streamlit app
streamlit run app.py
```

---

## 🌿 Git Collaboration Rules

- **Protected `main` branch:** Direct commits to `main` are prohibited.
- **Feature branches:** Develop on `feat/<member>-<module>` (e.g., `feat/utkarsh-infra-cleaner`).
- **Pull Requests:** Every PR should target a single module phase, include docstrings, pass `pytest -v`, and be reviewed by the downstream/upstream schema partner.

---

## 🔬 Scientific Guardrails & Limitations

- **Epistemic Separation:** Historical weather observations, statistical anomalies, spatial proximity exposure, assumed dependency rules, hypothetical user seeds, and simulated cascade outputs are strictly labeled separately across the UI and codebase.
- **Exposure ≠ Physical Failure:** An asset lying within a 25 km or 50 km storm buffer indicates geographic proximity, not verified physical destruction.
- **Non-Predictive Scope:** Chakravyu is an analytical and educational resilience exploration tool—not a real-time operational weather forecasting or emergency dispatch system.
- **Static Dependencies & Data Completeness:** Dependency edges reflect documented structural heuristics rather than live utility telemetry or grid load-flow models, and open-source OSM asset coverage may vary across rural districts.
