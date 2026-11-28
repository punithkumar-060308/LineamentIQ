# LineamentIQ — Judging Cheatsheet (`GSH-ISR-01`)

## Problem Statement → Feature Matrix

| GSH-ISR-01 Requirement | Where to Show in LineamentIQ |
|---|---|
| **1. Identify candidate faults** | 16-stage multi-scale (`3` resolutions × `3` streams: Optical, Terrain, SAR) pipeline + `Candidates` tab; all outputs labeled `CANDIDATE` until Senior Reviewer approval. |
| **2. Explain the evidence behind each one** | `Evidence` tab → **Evidence Constellation** radial graph, Plain-English & Gujarati sentence, YAML Rule vs. Random Forest ML scores, Feature Importances bar chart. |
| **3. Show where satellite data is insufficient** | **Blind-Spot Radar** (`B` key) + amber polygons (`dense_vegetation`, `low_relief`, `cloud_gaps`, `sar_distortion`). |
| **4. Tell ISR what to investigate next** | `Next Look` tab → **Expected Information Gain (EIG)** ranking with method (`Paleoseismic Trenching`, `ERT/GPR`, `UAV LiDAR`, `VHR Stereo`) & effort tier + 3D camera flight. |
| **Non-geological filtering** | Stage 7 flags roads, canals, embankments, and field grids in amber (`NON-GEO FLAG`) — **retained for audit, never deleted**. |
| **Critical-infrastructure screening** | `Site Shield` tab → Drop pin or click Khavda/Bhuj/Bhachau → `1/5/10 km` concentric rings, live exposure gauge, 1-click printable PDF report. |
| **Human-in-the-loop & auditability** | Role toggle (`Analyst` → Propose; `Senior Reviewer` → Approve), vertex drag editing, split, merge, undo, revert, and **SHA-256 Hash-Chained Ledger** with live integrity check. |

---

## Likely Judge Questions & Answers

1. **Q: Why use both a YAML rule score and a Random Forest classifier?**
   **A:** Rules encode domain transparency (inspectable weights in `scoring_weights.yaml`), while Random Forest captures non-linear combinations (e.g., high SAR + seismicity when optical/DEM are blind). Where they diverge (`Disagreement Map`), experts know to look first.
2. **Q: How do you handle faults hidden under Banni vegetation or monsoon clouds?**
   **A:** Each sensor stream extracts lineaments independently. Sentinel-1 SAR penetrates clouds and scrub canopy, so a fault visible in SAR + seismicity + InSAR gradient is still recovered, while Optical/DEM insufficiency is simultaneously flagged as a Blind Spot.
3. **Q: Are your activity labels (`likely_active`) a formal seismic hazard rating?**
   **A:** No—by design. Persistent banners, API metadata, and PDF reports state that activity classes are indicative screening priors requiring paleoseismic trenching and formal PSHA (IS 1893 / AERB context).
4. **Q: Can an analyst alter a geometry without trace?**
   **A:** No. Every detection, proposal, vertex move, split, merge, and approval writes a SHA-256 entry chained to the previous entry's hash. Modifying any historical row breaks verification immediately.
