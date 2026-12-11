# NOAA IBTrACS Cohort Selection Rationale & Methodology (Module 3)

**Module Owner:** Utkarsh (Module 3: Global Cyclone & Hurricane Intelligence)  
**Data Source:** NOAA National Centers for Environmental Information (NCEI) — IBTrACS v04r01 (`NI`, `SI`, `NA` basin archives)  
**Epistemic Classification:** `Historical Observation`

---

## 1. Why a Curated 8-Storm Cohort?

Loading all ~13,000+ global historical storms introduces heavy browser rendering latency and dilutes comparative clarity. Chakravyu curates **8 well-documented storms** spanning three ocean categories:

| Storm | Season | IBTrACS `SID` | Basin / Subbasin | Cohort Group | Selection Rationale |
|---|---|---|---|---|---|
| **Fani** | 2019 | `2019116N02090` | `NI` / `BB` | Bay of Bengal (Odisha) | Extremely Severe Cyclonic Storm; direct Puri landfall & Odisha grid impact benchmark |
| **Amphan** | 2020 | `2020136N10088` | `NI` / `BB` | Bay of Bengal (Odisha) | Super Cyclonic Storm; rapid intensification & coastal corridor sweep |
| **Yaas** | 2021 | `2021143N15090` | `NI` / `BB` | Bay of Bengal (Odisha) | Very Severe Cyclonic Storm; northern Odisha (Balasore/Bhadrak) landfall |
| **Dana** | 2024 | `2024295N15092` | `NI` / `BB` | Bay of Bengal (Odisha) | Recent severe Odisha coastal storm with full IBTrACS v04r01 coverage |
| **Tauktae** | 2021 | `2021133N10071` | `NI` / `AS` | Broader Indian Ocean | Arabian Sea contrast in track curvature & rapid intensification |
| **Idai** | 2019 | `2019063S18038` | `SI` / `MM` | Broader Indian Ocean | Southern Hemisphere clockwise track & multi-day longevity contrast |
| **Ian** | 2022 | `2022266N12294` | `NA` / `CS` | North Atlantic | Major Category 4/5 Atlantic hurricane for cross-basin intensity & speed comparison |
| **Maria** | 2017 | `2017260N12310` | `NA` | North Atlantic | Long-track Cape Verde major hurricane benchmark |

---

## 2. Wind-Averaging Caveat & Normalization

Regional Specialized Meteorological Centers (RSMCs) report sustained surface wind speeds over different averaging windows:
- **USA / NHC / JTWC (`USA_WIND`):** 1-minute sustained wind (knots)
- **IMD New Delhi (`NEWDELHI_WIND`):** 3-minute sustained wind (knots)

To keep cross-basin comparisons scientifically transparent:
1. Both raw agency-reported `wind_kt` and 1-minute sustained equivalent `wind_kt_1min_eq` (using `1.08` conversion factor when scaling 3-min IMD winds) are preserved.
2. **Minimum central sea-level pressure (`pressure_hpa`)** is prioritized as the primary averaging-period-independent intensity metric across basins.

---

## 3. Scope Limitation

Cross-basin comparisons (Atlantic hurricanes vs. Indian Ocean cyclones) are **strictly meteorological**. Geospatial infrastructure exposure and cascade simulations are executed exclusively on Odisha coastal study districts where validated local GIS layers exist.
