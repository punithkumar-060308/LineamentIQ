# LineamentIQ
### AI-Powered Lineament & Fault Intelligence for Critical Infrastructure Site Evaluation

<p align="center">
  <strong>Gujarat SpaceTech Hackathon | Problem Statement: GSH-ISR-01</strong>
  <br/>
  Institute of Seismological Research (ISR), Gujarat
</p>

<p align="center">
  <em>From satellite observations to explainable geological intelligence.</em>
</p>

---

## 🌍 Overview

**LineamentIQ** is an expert-in-the-loop, satellite-driven geospatial intelligence platform designed to identify, analyze, validate, and prioritize candidate geological lineaments and faults for critical infrastructure site evaluation.

Traditional fault and lineament interpretation relies heavily on manual examination of satellite imagery, terrain characteristics, geological maps, and field observations. This process can be subjective, time-consuming, and may overlook concealed or weakly expressed geological structures.

LineamentIQ addresses this challenge through a deterministic, multi-source geospatial analysis pipeline that integrates:

- Satellite optical imagery
- Synthetic Aperture Radar (SAR)
- Digital Elevation Models (DEM)
- Terrain derivatives
- Historical earthquake catalogs
- Drainage and geomorphological indicators
- Anthropogenic feature datasets

The platform combines classical geospatial image processing, machine learning, uncertainty estimation, and expert validation into one interactive scientific workspace.

**Our core principle: AI identifies candidates. Experts make geological decisions.**

Every automatically detected feature remains labelled as a **Candidate** until reviewed and accepted by an authorized expert.

---

## 🎯 Problem Statement

**GSH-ISR-01 — Institute of Seismological Research, Gujarat**

Fault and lineament interpretation from satellite imagery and terrain data is often subjective. Concealed structures, subtle geomorphological expressions, and weak geological signatures can be missed during conventional interpretation.

The objective is to develop a repeatable, data-driven methodology that:

1. Identifies potential faults and geological lineaments.
2. Explains the evidence supporting each candidate.
3. Quantifies uncertainty and data limitations.
4. Differentiates geological indicators from anthropogenic features.
5. Prioritizes locations requiring additional investigation.
6. Keeps geological experts in control of the final interpretation.

---

## ✨ Key Features

### 1. Multi-Source Lineament Detection

Extracts candidate lineaments independently from three primary data streams:

| Data Stream | Detection Indicators |
|---|---|
| Optical | Edges, tonal boundaries, linear surface patterns |
| Terrain | Hillshade, slope breaks, curvature, drainage anomalies |
| SAR | Backscatter boundaries, texture changes, structural edges |

Multi-scale processing helps identify structures at different spatial resolutions.

### 2. Evidence Constellation

An interactive evidence visualization that explains why a candidate was detected.

Each candidate is connected to evidence nodes representing:

- Optical alignment
- Terrain expression
- SAR response
- Seismicity alignment
- Drainage offsets
- Deformation proxy

Evidence strength is represented through visual intensity and distance.

### 3. Blind-Spot Radar

Identifies areas where available satellite observations are insufficient for reliable interpretation.

Potential reasons include:

- Dense vegetation
- Low topographic relief
- Cloud contamination
- Poor DEM resolution
- Insufficient SAR or optical quality

Blind spots are visualized as caution zones rather than incorrectly interpreted as fault-free areas.

### 4. Intelligent Evidence Fusion

Combines detections across independent data streams.

Candidates are categorized by the number of supporting streams:

- Single-stream evidence
- Two-stream agreement
- Three-stream agreement

Cross-stream agreement is an evidence indicator, not proof of geological validity.

### 5. Transparent Candidate Scoring

Every candidate receives two independent scores:

- **Rule-Based Score:** Uses configurable geological and geospatial evidence weights.
- **Machine Learning Score:** Uses a Random Forest classifier trained on synthetic data and available reference information.

Feature importance and method disagreement help experts understand the results.

### 6. Uncertainty Quantification

Uses bootstrap and Monte Carlo perturbations to estimate candidate score variability.

Outputs include:

- Estimated confidence interval
- Method disagreement
- Robustness indicators
- Sensitivity to scoring parameters

### 7. Seismicity Alignment

Integrates earthquake catalog information to investigate spatial and directional relationships between candidate structures and historical seismicity.

Earthquake proximity and orientation are treated as supporting indicators, not direct evidence of fault activity.

### 8. Site Shield

Allows users to select a proposed infrastructure location and evaluate nearby candidate structures.

Distance bands:

- 1 km
- 5 km
- 10 km

The screening interface displays nearby candidates, their supporting evidence, and data limitations.

### 9. Next Best Look

An active-learning-inspired recommendation engine prioritizes locations for additional geological investigation.

Suggested investigation methods include:

- Field reconnaissance
- Trenching
- Electrical Resistivity Tomography (ERT)
- Ground Penetrating Radar (GPR)
- LiDAR acquisition
- Higher-resolution satellite imagery

Each recommendation includes an information-priority score and estimated effort tier.

### 10. Expert-in-the-Loop Review

Supports a structured review workflow:

**Analyst → Senior Reviewer**

Available review actions:

- Accept
- Reject
- Edit
- Merge
- Split

Every review action is recorded in a tamper-evident, hash-chained provenance ledger.

### 11. Advanced Visualization

The platform incorporates:

- Interactive geospatial map
- 3D terrain visualization
- Hillshade and satellite layers
- Fault Lens
- Seismic Time Machine
- Animated candidate overlays
- Disagreement Map
- Sensitivity Lab
- Run Comparison
- Evidence Constellation

### 12. Ask LineamentIQ

A natural-language interface for querying candidate features.

Example:

> Show high-confidence candidate faults within 5 km of the Bhuj infrastructure site.

The system translates the request into transparent filters and highlights the matching candidates.

A rule-based fallback supports offline usage when an external AI service is unavailable.

### 13. Guided Demo Mode

A scripted, narrated demonstration that walks through the complete workflow:

1. Load the Kachchh study area.
2. Run the detection pipeline.
3. Explore a candidate.
4. Investigate blind spots.
5. Screen an infrastructure site.
6. Review next-best-look recommendations.
7. Export the results.

---

## 🗺️ Default Study Area

**Kachchh, Gujarat, India**

The initial demonstration focuses on the Kachchh region, providing a configurable Area of Interest (AOI) for geological lineament analysis.

The architecture supports additional study areas through user-defined geographic boundaries and compatible geospatial datasets.

---

## 🏗️ System Architecture

```mermaid
flowchart TD
    A[Satellite & Geospatial Data] --> B[Data Integration]
    B --> C[Common Spatial Grid]

    C --> D1[Optical Processing]
    C --> D2[Terrain Processing]
    C --> D3[SAR Processing]

    D1 --> E[Multi-Scale Lineament Extraction]
    D2 --> E
    D3 --> E

    E --> F[Candidate Fusion]
    F --> G[Anthropogenic Filtering]
    G --> H[Seismicity & Deformation Analysis]

    H --> I[Candidate Scoring]
    I --> J1[Rule-Based Model]
    I --> J2[Random Forest Model]

    J1 --> K[Uncertainty Estimation]
    J2 --> K

    K --> L[Blind-Spot & Detectability Analysis]
    L --> M[Validation & Site Screening]

    M --> N[Next Best Look]
    N --> O[Expert Review]

    O --> P[Provenance Ledger]
    O --> Q[Interactive Dashboard]
    Q --> R[Reports & Geospatial Exports]
```

---

## ⚙️ Technology Stack

### Backend

| Technology | Purpose |
|---|---|
| Python 3.11 | Core processing |
| FastAPI | REST API |
| Rasterio | Raster processing |
| NumPy | Numerical computation |
| SciPy | Scientific algorithms |
| Scikit-image | Image processing |
| OpenCV | Image enhancement |
| Shapely | Geometry operations |
| GeoPandas | Geospatial vector data |
| PyProj | Coordinate transformations |
| Scikit-learn | Machine learning |
| SQLAlchemy | Database ORM |
| SQLite | Local persistence |

### Frontend

| Technology | Purpose |
|---|---|
| React | User interface |
| Vite | Development and build |
| TypeScript | Type safety |
| MapLibre GL JS | Interactive maps |
| deck.gl | Geospatial visualization |
| Framer Motion | UI animations |
| GSAP | Advanced animations |
| Tailwind CSS | Styling |
| Zustand | State management |
| Recharts / D3 | Analytical visualization |
| cmdk | Command palette |
| i18next | English and Gujarati |

### Data Sources

| Dataset | Source | Purpose |
|---|---|---|
| DEM | SRTM / Copernicus DEM | Terrain analysis |
| Optical imagery | Sentinel-2 | Surface lineament detection |
| SAR imagery | Sentinel-1 | Radar-based structural indicators |
| Earthquakes | USGS Earthquake Catalog | Seismicity alignment |
| Roads and buildings | OpenStreetMap | Anthropogenic filtering |
| Geology and faults | Available geological references | Validation |

---

## 📡 Data Strategy

LineamentIQ supports two operational modes.

### Offline Demonstration Mode

A deterministic synthetic dataset generator creates:

- Digital Elevation Model
- Optical satellite-like imagery
- SAR-like backscatter
- Synthetic earthquake catalog
- Embedded known geological fault geometries
- Simulated stream offsets
- Roads and canals
- Field boundaries
- Vegetated concealed zones

This enables complete demonstrations without requiring internet access or external datasets.

The embedded synthetic fault geometries also provide known reference data for pipeline validation.

### Real Data Mode

The data acquisition pipeline supports retrieving available datasets from:

- SRTM / Copernicus DEM
- Sentinel-2 STAC catalogs
- Sentinel-1 STAC catalogs
- OpenStreetMap Overpass API
- USGS Earthquake Catalog
- Available geological reference datasets

If external sources are unavailable, the application falls back to synthetic data and clearly identifies the data provenance.

---

## 🔬 Processing Methodology

The LineamentIQ processing pipeline consists of the following stages.

| Stage | Processing | Output |
|---|---|---|
| 01 | Data integration and reprojection | Common spatial grid |
| 02 | Terrain derivatives | Hillshade, slope, curvature, TPI |
| 03 | Optical processing | PCA, band ratios, edges |
| 04 | SAR processing | Filtering, texture, edge indicators |
| 05 | Multi-scale detection | Candidate lineament segments |
| 06 | Evidence fusion | Consolidated candidates |
| 07 | Anthropogenic analysis | Overlap flags and reason codes |
| 08 | Seismicity analysis | Spatial and orientation indicators |
| 09 | Deformation proxy | Phase-gradient / coherence indicators |
| 10 | Candidate scoring | Rule-based and ML scores |
| 11 | Uncertainty estimation | Confidence intervals and disagreement |
| 12 | Detectability analysis | Blind-spot raster and polygons |
| 13 | Validation | Precision, recall, F1 and distance metrics |
| 14 | Site screening | Infrastructure proximity analysis |
| 15 | Next Best Look | Investigation recommendations |

Every run is designed to record:

- Processing parameters
- Random seed
- Dataset hashes
- Software version
- Execution metadata
- Generated candidate identifiers

---

## 📊 Validation & Benchmarking

LineamentIQ includes a dedicated Benchmark interface for evaluating detection performance against reference fault geometries.

### Evaluation Metrics

- Precision
- Recall
- F1-score
- Mean spatial distance
- Angular offset
- Candidate recovery rate

Validation supports a configurable spatial tolerance buffer.

### Synthetic Ground Truth

The offline benchmark uses embedded synthetic fault geometries to compare automatically detected candidates against known reference structures.

This provides repeatable evaluation, although synthetic benchmark performance must not be interpreted as real-world geological accuracy.

### Manual vs Automated Workflow

The benchmark also provides an estimated comparison between conventional manual interpretation time and the automated processing workflow.

Time savings are estimates and require field or institutional workflow validation.

---

## 🛡️ Scientific Integrity & Limitations

LineamentIQ is a geological investigation support system, not a seismic hazard prediction system.

Important distinctions:

1. Automatically extracted structures are candidate lineaments, not confirmed faults.
2. Multi-source agreement does not establish geological validity.
3. Historical earthquake alignment does not independently prove fault activity.
4. Deformation indicators generated from synthetic data are proxies, not actual InSAR measurements.
5. Activity classes are indicative and require geological investigation.
6. Synthetic benchmark results do not establish performance on real satellite imagery.
7. Missing or poor-quality satellite observations must be explicitly reported.
8. Final geological interpretation requires expert review and field validation.

**The platform does not replace formal seismic hazard assessment, geological field investigations, or statutory infrastructure siting procedures.**

IS 1893 and relevant AERB siting practices may provide regulatory and technical context, but LineamentIQ does not claim compliance or certification.

---

## 📂 Project Structure

```text
LineamentIQ/
│
├── backend/
│   ├── app/
│   │   ├── api/
│   │   ├── core/
│   │   ├── models/
│   │   ├── schemas/
│   │   ├── services/
│   │   ├── pipeline/
│   │   ├── repositories/
│   │   └── main.py
│   │
│   ├── tests/
│   └── requirements.txt
│
├── frontend/
│   ├── public/
│   ├── src/
│   │   ├── components/
│   │   ├── features/
│   │   ├── hooks/
│   │   ├── layouts/
│   │   ├── pages/
│   │   ├── services/
│   │   ├── stores/
│   │   ├── styles/
│   │   └── main.tsx
│   │
│   └── package.json
│
├── data/
│   ├── synthetic/
│   ├── uploads/
│   └── processed/
│
├── scripts/
│   ├── fetch_data.py
│   ├── generate_synthetic.py
│   └── demo.sh
│
├── config/
│   └── scoring_weights.yaml
│
├── docs/
│   ├── TECHNICAL.md
│   ├── PROPOSAL.md
│   └── JUDGING_CHEATSHEET.md
│
├── tests/
│
├── docker-compose.yml
├── Dockerfile
├── Makefile
├── README.md
└── .env.example
```

---

## 🚀 Getting Started

### Prerequisites

- Docker and Docker Compose
- Git
- 8 GB RAM recommended
- Modern web browser

For local development without Docker:

- Python 3.11
- Node.js 20+
- npm

### 1. Clone the Repository

```bash
git clone https://github.com/punithkumar-060308/LineamentIQ.git

cd LineamentIQ
```

### 2. Configure Environment

```bash
cp .env.example .env
```

Configure optional API credentials and application settings.

The offline demonstration does not require external API credentials.

### 3. Launch the Application

Using Docker:

```bash
docker compose up --build
```

Or using Make:

```bash
make run
```

### 4. Access the Application

| Service | URL |
|---|---|
| Frontend | http://localhost:5173 |
| Backend API | http://localhost:8000 |
| API Documentation | http://localhost:8000/docs |
| Alternative API Docs | http://localhost:8000/redoc |

---

## 🎬 Running the Guided Demo

The recommended way to experience LineamentIQ is through Guided Demo Mode.

```bash
make demo
```

Alternatively:

```bash
bash scripts/demo.sh
```

The demonstration performs the following workflow:

1. Generates or loads the synthetic Kachchh AOI.
2. Executes the complete detection pipeline.
3. Displays candidate geological lineaments.
4. Opens the Evidence Constellation.
5. Reveals data-insufficiency regions.
6. Screens a sample infrastructure location.
7. Displays Next Best Look recommendations.
8. Demonstrates expert review and provenance.
9. Exports the analysis results.

The guided presentation is designed to take approximately 90 seconds.

---

## 📤 Supported Exports

LineamentIQ supports exporting analysis outputs in:

| Format | Contents |
|---|---|
| GeoJSON | Candidate geometries and attributes |
| Shapefile | GIS-compatible vector features |
| CSV | Candidate properties and scores |
| PDF | Designed scientific screening report |

The PDF report includes:

- Study area overview
- Candidate lineament map
- Evidence summaries
- Rule-based and ML scores
- Uncertainty estimates
- Blind-spot analysis
- Infrastructure screening
- Recommended investigations
- Expert review status
- Provenance ledger reference
- Scientific limitations

All exports preserve candidate status and available provenance information.

---

## 🧪 Testing

Run backend tests:

```bash
pytest backend/tests/ -v
```

Run frontend tests:

```bash
cd frontend
npm test
```

Run the complete validation workflow:

```bash
make test
```

### Key Test Objectives

- Synthetic fault recovery performance
- Detection determinism
- API endpoint correctness
- Provenance ledger integrity
- Candidate geometry validation
- Scoring consistency
- Export correctness

The synthetic benchmark should report its measured precision, recall, and F1-score along with the configured acceptance threshold.

---

## 🧠 Innovation & Impact

LineamentIQ moves beyond conventional lineament extraction by combining geological evidence, satellite data quality, uncertainty estimation, and expert-directed investigation.

| Conventional Approach | LineamentIQ |
|---|---|
| Manual visual interpretation | Multi-source automated candidate detection |
| Subjective assessment | Transparent evidence-based scoring |
| Limited uncertainty reporting | Bootstrap-based uncertainty estimates |
| Possible missed concealed structures | Explicit detectability and blind-spot analysis |
| Static geological interpretation | Seismicity and deformation indicators |
| Manual prioritization | Next Best Look recommendations |
| Limited decision traceability | Hash-chained provenance ledger |
| Separate GIS workflows | Integrated geospatial intelligence workspace |

### Expected Impact

- More repeatable geological screening.
- Reduced dependence on manual first-pass interpretation.
- Better identification of locations requiring additional investigation.
- Improved transparency in geological decision support.
- Traceable expert review and interpretation history.
- A reusable framework for additional regions and datasets.

---

## 🗺️ Future Roadmap

- Integration of additional geological and geophysical datasets.
- Real Sentinel-1 InSAR deformation products.
- Improved geological classification using field-validated reference data.
- Advanced multi-temporal change detection.
- Additional regional geological models.
- Enhanced uncertainty calibration.
- Integration with institutional GIS workflows.
- Field survey feedback and model refinement.

---

## 👥 Team

**Project:** LineamentIQ  
**Hackathon:** Gujarat SpaceTech Hackathon  
**Problem Statement:** GSH-ISR-01  
**Organization:** Institute of Seismological Research (ISR), Gujarat

- **Team Name:** AstroMind
- **Institution:** Dayananda Sagar University, Harohalli, Bengaluru Rural, Karnataka

| Role | Name | GitHub / Email |
| :--- | :--- | :--- |
| **Team Lead** | Ashitha Anand Shet | `ashithaanandshet@gmail.com` |
| **Team Member** | Tejas G | `@Tejas-Shivaji` · `tejasg3121@gmail.com` |
| **Team Member** | Punithkumar B S | `@punithkumar-060308` · `punithkumar062008@gmail.com` |

---

## ⚖️ Disclaimer

LineamentIQ is an experimental research and decision-support prototype.

All automatically detected geological structures are candidates until validated by qualified experts.

Activity classifications are indicative only and must not be interpreted as seismic hazard classifications, earthquake predictions, or confirmation of active faults.

The platform is not a substitute for field investigations, formal seismic hazard assessment, or regulatory approval.

---

<p align="center">
  <strong>LineamentIQ</strong>
  <br/>
  <em>See the structure. Understand the evidence. Investigate with confidence.</em>
  <br/><br/>
  Built for the Gujarat SpaceTech Hackathon.
</p>