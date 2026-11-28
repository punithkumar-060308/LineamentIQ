"""Pydantic v2 request and response schemas for LineamentIQ API."""

from __future__ import annotations

from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, Field


class HealthResponse(BaseModel):
    status: str
    version: str
    active_dataset_id: str | None
    active_source_mode: str | None
    disclaimer: str


class DatasetOut(BaseModel):
    id: str
    name: str
    region: str
    source_mode: str
    fallback_reason: str | None
    bbox: list[float]
    target_crs: str
    pixel_size_m: float
    file_hashes: dict[str, str]
    metadata: dict[str, Any]
    created_at: datetime


class FetchRealRequest(BaseModel):
    name: str = "Kachchh Live STAC + USGS AOI"
    bbox: list[float] = Field(default_factory=lambda: [69.35, 23.05, 70.45, 23.75])
    seed: int = 42


class RunCreateRequest(BaseModel):
    dataset_id: str | None = None
    seed: int = 42
    parameters: dict[str, Any] | None = None


class RunSummaryOut(BaseModel):
    id: str
    dataset_id: str
    status: str
    current_stage: int
    stage_label: str
    seed: int
    code_version: str
    parameters: dict[str, Any]
    input_hashes: dict[str, str]
    validation: dict[str, Any]
    ml_importances: dict[str, float]
    raster_bounds: list[float]
    summary: dict[str, Any]
    error_message: str | None
    started_at: datetime
    completed_at: datetime | None


class CandidateOut(BaseModel):
    id: str
    run_id: str
    code: str
    name: str
    geometry: dict[str, Any]
    original_geometry: dict[str, Any]
    length_km: float
    strike_deg: float
    stream_count: int
    streams_present: list[str]
    scale_persistence: float
    optical_score: float
    terrain_score: float
    sar_score: float
    scarp_sharpness: float
    drainage_offset_score: float
    offset_streams_count: int
    seismicity_score: float
    aligned_eq_count: int
    earthquake_ids: list[str]
    deformation_score: float
    coherence_mean: float
    anthropogenic_flag: bool
    anthropogenic_overlap: float
    anthropogenic_reasons: list[str]
    rule_score: float
    ml_score: float
    confidence: float
    ci_low: float
    ci_high: float
    ci_half_width: float
    method_disagreement: float
    survival_rate: float
    feature_contributions: dict[str, float]
    activity_class: str
    review_status: str
    proposed_status: str | None
    reviewer_notes: str | None
    explanation_en: str
    explanation_gu: str
    matched_ref_name: str | None
    is_archived: bool


class BlindSpotOut(BaseModel):
    id: str
    run_id: str
    reason_code: str
    reason_label: str
    severity: float
    area_km2: float
    geometry: dict[str, Any]
    recommendation_hint: str


class RecommendationOut(BaseModel):
    id: str
    run_id: str
    rank: int
    title: str
    candidate_id: str | None
    blind_spot_id: str | None
    site_name: str | None
    lat: float
    lon: float
    eig_score: float
    suggested_method: str
    effort_tier: str
    rationale: str


class ReviewActionRequest(BaseModel):
    action: Literal[
        "propose_accept",
        "propose_reject",
        "approve_accept",
        "approve_reject",
        "edit_geometry",
        "split",
        "undo",
        "revert_original",
    ]
    actor_name: str = "Dr. A. Jadeja (ISR)"
    actor_role: Literal["analyst", "senior_reviewer"] = "analyst"
    notes: str | None = None
    geometry: dict[str, Any] | None = None
    split_vertex_index: int | None = None


class MergeCandidatesRequest(BaseModel):
    run_id: str
    primary_candidate_id: str
    secondary_candidate_id: str
    actor_name: str = "Dr. A. Jadeja (ISR)"
    actor_role: Literal["analyst", "senior_reviewer"] = "analyst"
    notes: str | None = None


class LedgerEntryOut(BaseModel):
    seq_index: int
    entry_id: str
    run_id: str
    candidate_id: str | None
    actor_name: str
    actor_role: str
    action: str
    before_state: dict[str, Any] | None
    after_state: dict[str, Any] | None
    notes: str | None
    timestamp_iso: str
    prev_hash: str
    entry_hash: str


class LedgerVerifyOut(BaseModel):
    valid: bool
    checked_count: int
    head_hash: str
    broken_at_index: int | None = None
    detail: str


class SiteOut(BaseModel):
    id: str
    dataset_id: str
    name: str
    category: str
    lat: float
    lon: float
    importance_tier: str


class SiteScreenRequest(BaseModel):
    run_id: str
    name: str = "Custom Screening Site"
    category: str = "Critical Infrastructure"
    lat: float
    lon: float


class SiteBandHit(BaseModel):
    candidate_id: str
    code: str
    name: str
    distance_km: float
    band: Literal["1km", "5km", "10km"]
    confidence: float
    activity_class: str
    review_status: str
    anthropogenic_flag: bool
    explanation_en: str


class SiteScreenResult(BaseModel):
    site_name: str
    category: str
    lat: float
    lon: float
    indicative_exposure_score: float
    exposure_tier: Literal["Elevated", "Moderate", "Low"]
    closest_candidate_km: float | None
    counts_by_band: dict[str, int]
    in_blind_spot: bool
    blind_spot_reasons: list[str]
    nearby_candidates: list[SiteBandHit]
    disclaimer: str


class SensitivityRequest(BaseModel):
    weights: dict[str, float]
    anthropogenic_penalty: float = 0.42
    confidence_threshold: float = 0.45


class SensitivityItemOut(BaseModel):
    candidate_id: str
    code: str
    base_score: float
    new_score: float
    delta: float
    survives: bool
    robust: bool


class SensitivityResult(BaseModel):
    run_id: str
    surviving_count: int
    total_count: int
    items: list[SensitivityItemOut]


class RunCompareOut(BaseModel):
    run_a_id: str
    run_b_id: str
    matched: list[dict[str, Any]]
    added_in_b: list[CandidateOut]
    removed_from_a: list[CandidateOut]
    summary: dict[str, Any]


class AssistantQueryRequest(BaseModel):
    run_id: str
    query: str


class FilterChip(BaseModel):
    key: str
    label: str
    value: Any


class AssistantQueryResponse(BaseModel):
    query: str
    mode: Literal["claude", "rule_fallback"]
    answer: str
    filter_chips: list[FilterChip]
    filters: dict[str, Any]
    matched_candidate_ids: list[str]
    fly_to: dict[str, float] | None = None
