# LineamentIQ — Technical Architecture & Problem Mapping (`GSH-ISR-01`)

## 1. End-to-End 16-Stage Deterministic Pipeline
Every pipeline execution receives an integer `seed` (default `42`), records SHA-256 hashes of every input GeoTIFF/GeoJSON/JSON file, logs YAML parameters and `code_version`, and persists outputs atomically to SQLite while streaming progress over `/ws/progress`.

| Stage | Module | Method & Output |
|---|---|---|
| 1 | `s01_integration.py` | Reprojects DEM, 4-band Optical, 2-band SAR, Cloud Mask, and Deformation Proxy to a common `EPSG:32642` (UTM 42N) metric grid; computes SHA-256 input hashes. |
| 2 | `s02_terrain.py` | 8-azimuth hillshades (`0°–315°`), composite relief, slope, aspect, curvature, 7-px TPI, incised valley stream network, and local channel deflection (**drainage-offset proxy**). |
| 3 | `s03_optical.py` | Sign-canonical SVD PCA (`PC1–PC3`), NDVI, ferric iron ratio, and Sobel edge enhancement attenuated by `1 - cloud_mask`. |
| 4 | `s04_sar.py` | Adaptive Lee speckle filtering on VV/VH backscatter, local coefficient-of-variation texture, and multi-look gradient + ridge edges unaffected by cloud/canopy. |
| 5 | `s05_extraction.py` | Independent multi-scale extraction at `1.0x`, `0.65x`, `0.45x` resolutions across all 3 streams using Canny, skeletonization, Probabilistic Hough, OpenCV `HoughLinesP`, and collinear graph merging. |
| 6 | `s06_fusion.py` | Clusters segments across streams within `1.85 km` corridor & `16°` strike tolerance; computes `stream_count` (`1..3`) and medial unified traces. |
| 7 | `s07_filtering.py` | Overlays candidates against roads, canals, embankments, and rectilinear field grids. **Flags (`anthropogenic_flag=True`, reason codes) — never deletes.** |
| 8 | `s08_seismicity.py` | Associates catalog earthquakes within `6.5 km` corridor using exponential distance decay, magnitude weighting, and strike-proxy alignment. |
| 9 | `s09_deformation.py` | Samples LOS velocity gradient proxy and interferometric coherence across fault corridors (`is_proxy=True`). |
| 10 | `s10_scoring.py` | Computes transparent YAML weighted **Rule Score** + deterministic **Random Forest Classifier (`ML Score`)** with feature importances. |
| 11 | `s11_uncertainty.py` | 100-iteration seeded Monte-Carlo perturbation (`±20%` weight jitter + observation noise) yielding 90% CI, `survival_rate`, `method_disagreement`, and EN/GU explanations. |
| 12 | `s12_blind_spots.py` | Rasterizes detectability insufficiency (`NDVI > 0.48`, `slope < 0.55°`, `cloud_mask > 0.40`, `slope > 24°`) and vectorizes smoothed polygons (`>= 6 km²`). |
| 13 | `s13_activity.py` | Assigns indicative `activity_class` (`likely_active`, `possibly_active`, `unknown`) while preserving `review_status="candidate"`. |
| 14 | `s14_validation.py` | Evaluates length-weighted Precision, Recall, F1, mean distance, angular error across `250m–5000m` buffers, plus geophysical line & field point corroboration. |
| 15 | `s15_site_screening.py` | Screens infrastructure pins across `1 / 5 / 10 km` bands with proximity-weighted exposure index and blind-spot overlap alerts. |
| 16 | `s16_next_best_look.py` | Ranks ISR field targets by `EIG = confidence × uncertainty × insufficiency × site_proximity` with method (`Trenching`, `ERT/GPR`, `UAV LiDAR`, `VHR Stereo`) & effort tier. |

---

## 2. Cryptographic Provenance & Role-Based Governance
- Every detection (`detect_candidate`) and human edit (`propose_accept`, `propose_reject`, `approve_accept`, `approve_reject`, `edit_geometry`, `split`, `merge`, `undo`, `revert_original`) appends a row to `provenance_ledger`.
- Each entry computes `SHA-256(canonical_json(payload + prev_hash))`. `GET /api/ledger/verify` recomputes every link from genesis (`0*64`) to head.
- Analysts can propose statuses and edit/split/merge geometry; only **Senior Reviewers** can finalize `accepted` or `rejected` (enforced server-side with HTTP 403).

---

## 3. Assumptions & Limitations
1. **Surface Expression Dependency:** Optical and DEM streams detect surface scarps and tonal contrasts; buried basement faults in flat salt/alluvial plains require SAR dielectric sensitivity and geophysical follow-up (ERT/GPR).
2. **Deformation Proxy Scope:** Single-epoch LOS gradient is an indicator proxy; full multi-year PS-InSAR/SBAS stacking is planned for production integration.
3. **Siting Governance:** LineamentIQ supports preliminary corridor screening in alignment with IS 1893 / AERB workflow contexts; it does not replace site-specific PSHA or paleoseismic trenching.
