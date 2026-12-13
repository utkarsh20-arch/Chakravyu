# 🌀 Chakravyu — Disaster & Grid Resilience Platform

**HackOdisha (NIT Rourkela) | Track: Open Innovation**

**Chakravyu** is an integrated geospatial, hydrometeorological, and infrastructure resilience decision-support platform built for **Odisha coastal preparedness** and academic evaluation. It synthesizes historical rainfall anomalies, multi-basin tropical cyclone best-track analytics, geospatial infrastructure exposure, and deterministic cascading disruption simulations into interactive Streamlit and React dashboards.

---

## 🎯 Core Capabilities

1. **Geospatial Infrastructure Exposure & Dependency Mapping**
   - Unifies **5,001** cleaned OpenStreetMap assets across **8 Odisha coastal study districts** (`Balasore`, `Bhadrak`, `Cuttack`, `Ganjam`, `Jagatsinghpur`, `Kendrapara`, `Khordha`, `Puri`) and 7 critical categories (Hospitals, Power Substations, Telecom Towers, Water Supply Plants, Cyclone Shelters, Major Roads, and Bridges).
   - Computes metric distances (UTM Zone 45N / `EPSG:32645`), multi-ring proximity buffers (`25 km`, `50 km`, `100 km`), district rainfall anomaly joins, and **2,185** directed dependency edges (`dependency_edges.csv`).
2. **Multi-Basin Cyclone & Hurricane Intelligence**
   - Processes official **NOAA IBTrACS v04r01** best-track records across a curated 8-storm cohort: Bay of Bengal cyclones (`Fani`, `Amphan`, `Yaas`, `Dana`), broader Indian Ocean cyclones (`Tauktae`, `Idai`), and North Atlantic hurricanes (`Ian`, `Maria`).
   - Computes vectorized Haversine step displacements, translational speeds, central sea-level pressure lifecycles, and landfall timing.
3. **Quantitative Rainfall & Anomaly Analytics**
   - Cleans and standardizes **20,456** daily precipitation records (2018–2024) across all 8 coastal districts.
   - Identifies extreme rainfall anomalies using parametric Z-scores (`Z > 2.0`), Interquartile Range (IQR), 95th percentile thresholds, and Scikit-learn `IsolationForest` rolling-window checks, cross-referenced with cyclone passage windows (`±72h`).
4. **Directed Graph Cascade Simulation & Pre-Impact Triage**
   - Models inter-asset functional dependencies as a `NetworkX DiGraph`.
   - Executes deterministic, stage-wise BFS disruption propagation from user-selected hypothetical seed nodes, with cycle guarding, shortest impact paths, and side-by-side scenario comparisons.

---

## 🏗️ Five-Layer System Architecture

1. **Layer 1 — Data Sources:** Open-Meteo ERA5 Rainfall Archive, NOAA IBTrACS v04r01, OpenStreetMap Overpass Extracts, Administrative District Boundaries.
2. **Layer 2 — Data Preparation & Validation:** Standardized ISO-8601 dates, `EPSG:4326` coordinates, metric `EPSG:32645` projections, and canonical district keys.
3. **Layer 3 — Analytical Modules:** Schema-validated datasets (`data/processed/`) and modular Python APIs (`src/modules/`).
4. **Layer 4 — Cascade Simulation Engine:** `NetworkX` directed graph ingestion, stage-wise propagation, and scenario comparison APIs.
5. **Layer 5 — Web Applications:** Six-page Streamlit dashboard, plus a React frontend backed by FastAPI and the existing Python analytics.

---

## 👥 Team & Module Ownership

| Member | Role / Owned Modules | Core Responsibilities |
|--------|----------------------|-----------------------|
| **Utkarsh** | **Backend Data Engineering & Analytical Modules (Modules 1, 2 & 3)** | Infrastructure cleaning, exposure buffers & dependency graph datasets (`infra_cleaner.py`, `spatial_exposure.py`, `dependency_builder.py`); NOAA IBTrACS cyclone loader, Haversine kinematics & API (`cyclone_loader.py`, `cyclone_analytics.py`, `cyclone_api.py`); Rainfall cleaning, Z-score/IQR/`IsolationForest` analytics & API (`rainfall_cleaner.py`, `rainfall_analytics.py`, `rainfall_api.py`); Pytest suites (`19` passing checks) |
| **Amulya** | **Infrastructure Dependency Graph & Cascade Simulation (Module 4)** | Synthetic graph benchmark, `NetworkX DiGraph` BFS cascade propagation (`cascade_engine.py`), scenario comparison & network visualizations (`cascade_api.py`), cascade Pytest suite |
| **Ritika, Daksh & Sankit** | **Website, UI/UX, Frontend & Application Integration (Module 5)** | 6-page Streamlit architecture (`app.py`, `pages/`), reusable UI components & CSS design system (`src/ui/`), interactive Plotly/Folium dashboard wiring, defensive error handling, end-to-end `AppTest` integration & Streamlit Community Cloud deployment |

---

## 📁 Repository Structure

```text
Chakravyu/
├── app.py                              # Main Streamlit entry point & Overview page
├── api.py                              # FastAPI endpoints for the React dashboard
├── code/                               # React + Vite frontend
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
│   ├── modules/                        # Backend domain modules & APIs (Utkarsh & Amulya)
│   └── ui/                             # Reusable UI components & custom CSS (Ritika, Daksh, Sankit)
├── tests/                              # Automated Pytest verification suite
│   ├── test_infrastructure.py          # Module 1 tests (10 checks)
│   ├── test_cyclone.py                 # Module 3 tests (4 checks)
│   ├── test_rainfall.py                # Module 2 tests (5 checks)
│   ├── test_cascade.py                 # Module 4 tests
│   └── test_app_integration.py         # Module 5 end-to-end AppTest checks
├── docs/                               # Data dictionaries, dependency assumptions, verification maps
├── requirements.txt                    # Pinned Python dependencies
└── README.md
```

---

## ⚙️ Local Setup & Testing

```bash
# 1. Clone the repository
git clone https://github.com/utkarsh20-arch/Chakravyu.git
cd Chakravyu

# 2. Create and activate a virtual environment (recommended)
python -m venv venv
# Windows:
venv\Scripts\activate
# macOS/Linux:
# source venv/bin/activate

# 3. Install dependencies
pip install -r requirements.txt

# 4. Run the automated test suite
python -m pytest -v tests/

# 5. Launch the Streamlit app
streamlit run app.py
```

### React dashboard with FastAPI

The React dashboard reads the processed datasets through FastAPI; cascade comparisons run through the Python NetworkX engine. Start both processes in separate terminals from the repository root:

```powershell
# Terminal 1: API
uvicorn api:app --reload --port 8000
```

```powershell
# Terminal 2: React development server
cd frontend
corepack pnpm install --frozen-lockfile
corepack pnpm dev
```

Open `http://localhost:8443`. For a single-process preview, build React with `corepack pnpm build` inside `frontend`, then start FastAPI; it serves `frontend/dist` when that directory exists. Restart FastAPI after regenerating the dependency datasets so its cached graph is refreshed.

### Deploy the React dashboard

The root `Dockerfile` builds the React app and runs it with FastAPI in one service. To deploy on Render, create a **Web Service**, connect this repository, select the branch to deploy, and choose the Docker runtime. Render will use the root `Dockerfile` and provide the `PORT` environment variable automatically. The frontend and `/api` endpoints are served from the same origin; no separate static-site service or CORS configuration is needed.

The service uses the committed files in `data/processed/`. Check `/api/dashboard` after deployment; it should return the dashboard data. The existing Streamlit app can continue to be deployed separately through Streamlit Community Cloud.

---

## 🌿 Git Collaboration Rules

- **Protected `main` branch:** Direct commits to `main` are discouraged; merge via Pull Requests.
- **Feature branches:** Develop on `feat/<member>-<module>` (e.g., `feat/utkarsh-infra-cleaner`, `feat/utkarsh-cyclone-intelligence`, `feat/utkarsh-rainfall-intelligence`).
- **Pull Requests:** Include docstrings, pass `python -m pytest -v`, and review upstream/downstream schema contracts before merging.

---

## 🔬 Scientific Guardrails & Limitations

- **Epistemic Separation:** Historical weather observations, statistical anomalies, spatial proximity exposure, assumed dependency rules, hypothetical user seeds, and simulated cascade outputs are strictly labeled separately across the UI and codebase.
- **Exposure ≠ Physical Failure:** An asset lying within a `25 km` or `50 km` storm buffer indicates geographic proximity, not verified physical destruction.
- **Non-Predictive Scope:** Chakravyu is an analytical and educational resilience exploration tool—not a real-time operational weather forecasting or emergency dispatch system.
- **Static Dependencies & Data Completeness:** Dependency edges reflect documented structural heuristics rather than live utility telemetry or grid load-flow models, and open-source OSM asset coverage varies across rural districts.
