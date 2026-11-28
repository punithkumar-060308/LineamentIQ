# LineamentIQ — Hackathon Pitch Deck & Speaker Notes (`GSH-ISR-01`)

## Slide 1 — Title: LineamentIQ
**Visual:** Dark-navy Kachchh 3D relief hero with glowing teal fault traces.
**Speaker Notes:** "Good afternoon. I'm presenting LineamentIQ for problem GSH-ISR-01: an expert-in-the-loop, multi-sensor system that maps, explains, validates, and prioritizes active lineaments for ISR's critical-infrastructure siting."

## Slide 2 — The Problem
**Key Points:** Manual photo-interpretation of lineaments is subjective, hard to reproduce across analysts, misses faults concealed under vegetation/alluvium/clouds, and blurs natural scarps with roads or canals.
**Speaker Notes:** "In Kachchh, dense scrub in Banni, flat salt pans in the Rann, and monsoon clouds hide subtle tectonic traces—while highways and canals create false positives."

## Slide 3 — Our Solution: Map, Explain, Expose Blind Spots, Guide ISR
**Key Points:** 16-stage deterministic pipeline; Optical + 8-Azimuth Terrain + SAR fusion; dual YAML Rule + Random Forest ML scoring; every feature stays `CANDIDATE` until Senior Reviewer approval.
**Speaker Notes:** "We never present black-box certainty. LineamentIQ shows what evidence supports each trace, where satellite data is blind, and where ISR should deploy next."

## Slide 4 — Multi-Sensor Datasets & Real-Data Fallback
**Key Points:** Copernicus DEM, Sentinel-2 L2A, Sentinel-1 SAR VV/VH, OSM Overpass, USGS Earthquake Catalog, plus seeded synthetic Kachchh benchmark with embedded concealed Banni fault and stream offsets.
**Speaker Notes:** "Everything runs cleanly with live STAC/USGS feeds and falls back automatically to our validated synthetic Kachchh basin offline."

## Slide 5 — Signature Innovations
**Key Points:** Evidence Constellation, Fault Lens & Swipe Compare, Blind-Spot Radar, Seismic Time Machine (1985–2026), Site Shield (1/5/10 km + 1-click PDF), Sensitivity Lab, Disagreement Map, Ask LineamentIQ, SHA-256 Provenance Ledger.
**Speaker Notes:** "Notice how Fault Lens lets a geologist drag SAR over optical haze to spot the concealed Banni structure, and Disagreement Map highlights exactly where Rule weights and Random Forest disagree."

## Slide 6 — Benchmark & Validation
**Key Points:** Length-weighted Precision/Recall/F1 across 250 m–5 km buffers; automated anthropogenic flagging (`ROAD_CORRIDOR_NH27`, `CANAL_EMBANKMENT`); ~14–22 analyst hours reduced to ~4 s first-pass + focused expert review (indicative estimate).
**Speaker Notes:** "We retain flagged roads and canals in amber instead of silently deleting them, giving reviewers complete transparency."

## Slide 7 — Honest Limitations & Roadmap
**Key Points:** Indicative activity tags only (not a seismic hazard determination; IS 1893 / AERB context); multi-temporal SBAS InSAR integration, multi-orbit ascending/descending SAR fusion, and ISR enterprise PostgreSQL/PostGIS deployment on roadmap.
**Speaker Notes:** "By explicitly exposing satellite blind spots and cryptographically hashing every expert edit, LineamentIQ earns scientific trust for critical siting decisions."
