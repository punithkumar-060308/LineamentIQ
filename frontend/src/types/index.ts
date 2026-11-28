export type ActorRole = "analyst" | "senior_reviewer";
export type ReviewStatus = "candidate" | "accepted" | "rejected";
export type ActivityClass = "likely_active" | "possibly_active" | "unknown";
export type ActiveTab =
  | "layers"
  | "candidates"
  | "evidence"
  | "sensitivity"
  | "validation"
  | "sites"
  | "next_look"
  | "provenance";

export type RasterLayerKey =
  | "none"
  | "hillshade"
  | "optical_rgb"
  | "optical_pca"
  | "sar_vv"
  | "slope_tpi"
  | "deformation";

export interface GeoJsonLineString {
  type: "LineString";
  coordinates: [number, number][];
}

export interface GeoJsonPolygon {
  type: "Polygon" | "MultiPolygon";
  coordinates: unknown;
}

export interface Dataset {
  id: string;
  name: string;
  region: string;
  source_mode: string;
  fallback_reason: string | null;
  bbox: [number, number, number, number];
  target_crs: string;
  pixel_size_m: number;
  file_hashes: Record<string, string>;
  metadata: Record<string, unknown>;
  created_at: string;
}

export interface ValidationCurvePoint {
  tolerance_m: number;
  precision: number;
  recall: number;
  f1: number;
}

export interface ValidationMetrics {
  tolerance_m: number;
  precision: number;
  recall: number;
  f1: number;
  mean_distance_m: number | null;
  mean_angle_deg: number | null;
  ref_count: number;
  detected_non_anthro_count: number;
  geophysical_corroborations: number;
  geophysical_total?: number;
  field_point_hits: number;
  field_point_total?: number;
  matched_refs: {
    code: string;
    name: string;
    recall_fraction: number;
    concealed: boolean;
  }[];
  curve?: ValidationCurvePoint[];
}

export interface RunSummary {
  id: string;
  dataset_id: string;
  status: "queued" | "running" | "completed" | "failed";
  current_stage: number;
  stage_label: string;
  seed: number;
  code_version: string;
  parameters: Record<string, unknown>;
  input_hashes: Record<string, string>;
  validation: ValidationMetrics;
  ml_importances: Record<string, number>;
  raster_bounds: [number, number, number, number];
  summary: {
    candidate_count?: number;
    tectonic_candidate_count?: number;
    anthropogenic_flagged_count?: number;
    blind_spot_count?: number;
    blind_spot_area_km2?: number;
    recommendation_count?: number;
    site_screenings?: SiteScreenResult[];
    validation_f1?: number;
    source_mode?: string;
  };
  error_message: string | null;
  started_at: string;
  completed_at: string | null;
}

export interface CandidateFault {
  id: string;
  run_id: string;
  code: string;
  name: string;
  geometry: GeoJsonLineString;
  original_geometry: GeoJsonLineString;
  length_km: number;
  strike_deg: number;
  stream_count: number;
  streams_present: string[];
  scale_persistence: number;
  optical_score: number;
  terrain_score: number;
  sar_score: number;
  scarp_sharpness: number;
  drainage_offset_score: number;
  offset_streams_count: number;
  seismicity_score: number;
  aligned_eq_count: number;
  earthquake_ids: string[];
  deformation_score: number;
  coherence_mean: number;
  anthropogenic_flag: boolean;
  anthropogenic_overlap: number;
  anthropogenic_reasons: string[];
  rule_score: number;
  ml_score: number;
  confidence: number;
  ci_low: number;
  ci_high: number;
  ci_half_width: number;
  method_disagreement: number;
  survival_rate: number;
  feature_contributions: Record<string, number>;
  activity_class: ActivityClass;
  review_status: ReviewStatus;
  proposed_status: string | null;
  reviewer_notes: string | null;
  explanation_en: string;
  explanation_gu: string;
  matched_ref_name: string | null;
  is_archived: boolean;
}

export interface BlindSpotZone {
  id: string;
  run_id: string;
  reason_code: string;
  reason_label: string;
  severity: number;
  area_km2: number;
  geometry: GeoJsonPolygon;
  recommendation_hint: string;
}

export interface RecommendationItem {
  id: string;
  run_id: string;
  rank: number;
  title: string;
  candidate_id: string | null;
  blind_spot_id: string | null;
  site_name: string | null;
  lat: number;
  lon: number;
  eig_score: number;
  suggested_method: string;
  effort_tier: string;
  rationale: string;
}

export interface InfrastructureSite {
  id: string;
  dataset_id: string;
  name: string;
  category: string;
  lat: number;
  lon: number;
  importance_tier: string;
}

export interface SiteBandHit {
  candidate_id: string;
  code: string;
  name: string;
  distance_km: number;
  band: "1km" | "5km" | "10km";
  confidence: number;
  activity_class: ActivityClass;
  review_status: ReviewStatus;
  anthropogenic_flag: boolean;
  explanation_en: string;
}

export interface SiteScreenResult {
  site_name: string;
  category: string;
  lat: number;
  lon: number;
  indicative_exposure_score: number;
  exposure_tier: "Elevated" | "Moderate" | "Low";
  closest_candidate_km: number | null;
  counts_by_band: Record<string, number>;
  in_blind_spot: boolean;
  blind_spot_reasons: string[];
  nearby_candidates: SiteBandHit[];
  disclaimer: string;
}

export interface LedgerEntry {
  seq_index: number;
  entry_id: string;
  run_id: string;
  candidate_id: string | null;
  actor_name: string;
  actor_role: string;
  action: string;
  before_state: Record<string, unknown> | null;
  after_state: Record<string, unknown> | null;
  notes: string | null;
  timestamp_iso: string;
  prev_hash: string;
  entry_hash: string;
}

export interface LedgerVerifyResult {
  valid: boolean;
  checked_count: number;
  head_hash: string;
  broken_at_index: number | null;
  detail: string;
}

export interface SensitivityItem {
  candidate_id: string;
  code: string;
  base_score: number;
  new_score: number;
  delta: number;
  survives: boolean;
  robust: boolean;
}

export interface SensitivityResult {
  run_id: string;
  surviving_count: number;
  total_count: number;
  items: SensitivityItem[];
}

export interface FilterChip {
  key: string;
  label: string;
  value: unknown;
}

export interface AssistantResponse {
  query: string;
  mode: "claude" | "rule_fallback";
  answer: string;
  filter_chips: FilterChip[];
  filters: Record<string, unknown>;
  matched_candidate_ids: string[];
  fly_to: { lat: number; lon: number; zoom: number } | null;
}

export interface EarthquakeFeature {
  type: "Feature";
  properties: {
    id: string;
    year: number;
    timestamp: string;
    magnitude: number;
    depth_km: number;
    strike_proxy_deg?: number;
    source_fault?: string;
  };
  geometry: {
    type: "Point";
    coordinates: [number, number];
  };
}

export interface GeoJsonFeatureCollection {
  type: "FeatureCollection";
  features: Array<{
    type: "Feature";
    properties: Record<string, unknown>;
    geometry: Record<string, unknown>;
  }>;
}

export interface PipelineProgressEvent {
  type: "pipeline_progress" | "pipeline_complete" | "pipeline_error";
  run_id: string;
  status: string;
  stage_index?: number;
  total_stages?: number;
  stage_key?: string;
  stage_label?: string;
  pct?: number;
  detail?: string;
  error?: string;
}
