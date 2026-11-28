"""SQLAlchemy ORM models for datasets, runs, candidates, blind spots, sites, recommendations, and tamper-evident ledger."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from sqlalchemy import Boolean, DateTime, Float, ForeignKey, Integer, JSON, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class Dataset(Base):
    """Registered study area dataset (synthetic, real, hybrid, or uploaded)."""

    __tablename__ = "datasets"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    region: Mapped[str] = mapped_column(String(120), default="Kachchh, Gujarat")
    source_mode: Mapped[str] = mapped_column(String(32), default="synthetic")
    fallback_reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    bbox_json: Mapped[list[float]] = mapped_column(JSON, nullable=False)
    target_crs: Mapped[str] = mapped_column(String(32), default="EPSG:32642")
    pixel_size_m: Mapped[float] = mapped_column(Float, default=250.0)
    data_dir: Mapped[str] = mapped_column(Text, nullable=False)
    file_hashes_json: Mapped[dict[str, str]] = mapped_column(JSON, default=dict)
    metadata_json: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    runs: Mapped[list["PipelineRun"]] = relationship(back_populates="dataset", cascade="all, delete-orphan")


class PipelineRun(Base):
    """Deterministic, seeded, versioned execution of the 16-stage LineamentIQ pipeline."""

    __tablename__ = "pipeline_runs"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    dataset_id: Mapped[str] = mapped_column(ForeignKey("datasets.id", ondelete="CASCADE"), nullable=False)
    status: Mapped[str] = mapped_column(String(32), default="queued")
    current_stage: Mapped[int] = mapped_column(Integer, default=0)
    stage_label: Mapped[str] = mapped_column(String(160), default="Queued")
    seed: Mapped[int] = mapped_column(Integer, default=42)
    code_version: Mapped[str] = mapped_column(String(32), default="1.0.0")
    parameters_json: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)
    input_hashes_json: Mapped[dict[str, str]] = mapped_column(JSON, default=dict)
    validation_json: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)
    ml_importances_json: Mapped[dict[str, float]] = mapped_column(JSON, default=dict)
    raster_bounds_json: Mapped[list[float]] = mapped_column(JSON, default=list)
    summary_json: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    dataset: Mapped["Dataset"] = relationship(back_populates="runs")
    candidates: Mapped[list["CandidateFault"]] = relationship(back_populates="run", cascade="all, delete-orphan")
    blind_spots: Mapped[list["BlindSpotZone"]] = relationship(back_populates="run", cascade="all, delete-orphan")
    recommendations: Mapped[list["Recommendation"]] = relationship(back_populates="run", cascade="all, delete-orphan")


class CandidateFault(Base):
    """Extracted lineament/fault candidate with multi-stream evidence, uncertainty, and review workflow."""

    __tablename__ = "candidate_faults"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    run_id: Mapped[str] = mapped_column(ForeignKey("pipeline_runs.id", ondelete="CASCADE"), index=True)
    code: Mapped[str] = mapped_column(String(32), nullable=False)
    name: Mapped[str] = mapped_column(String(160), nullable=False)
    geometry_json: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False)
    original_geometry_json: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False)
    length_km: Mapped[float] = mapped_column(Float, nullable=False)
    strike_deg: Mapped[float] = mapped_column(Float, nullable=False)

    # Multi-stream & fusion metrics
    stream_count: Mapped[int] = mapped_column(Integer, default=1)
    streams_present: Mapped[list[str]] = mapped_column(JSON, default=list)
    scale_persistence: Mapped[float] = mapped_column(Float, default=0.5)
    optical_score: Mapped[float] = mapped_column(Float, default=0.0)
    terrain_score: Mapped[float] = mapped_column(Float, default=0.0)
    sar_score: Mapped[float] = mapped_column(Float, default=0.0)
    scarp_sharpness: Mapped[float] = mapped_column(Float, default=0.0)
    drainage_offset_score: Mapped[float] = mapped_column(Float, default=0.0)
    offset_streams_count: Mapped[int] = mapped_column(Integer, default=0)
    seismicity_score: Mapped[float] = mapped_column(Float, default=0.0)
    aligned_eq_count: Mapped[int] = mapped_column(Integer, default=0)
    earthquake_ids_json: Mapped[list[str]] = mapped_column(JSON, default=list)
    deformation_score: Mapped[float] = mapped_column(Float, default=0.0)
    coherence_mean: Mapped[float] = mapped_column(Float, default=0.5)

    # Anthropogenic non-geological flag (flag, never delete)
    anthropogenic_flag: Mapped[bool] = mapped_column(Boolean, default=False)
    anthropogenic_overlap: Mapped[float] = mapped_column(Float, default=0.0)
    anthropogenic_reasons: Mapped[list[str]] = mapped_column(JSON, default=list)

    # Dual scoring & uncertainty
    rule_score: Mapped[float] = mapped_column(Float, default=0.5)
    ml_score: Mapped[float] = mapped_column(Float, default=0.5)
    confidence: Mapped[float] = mapped_column(Float, default=0.5)
    ci_low: Mapped[float] = mapped_column(Float, default=0.35)
    ci_high: Mapped[float] = mapped_column(Float, default=0.65)
    ci_half_width: Mapped[float] = mapped_column(Float, default=0.15)
    method_disagreement: Mapped[float] = mapped_column(Float, default=0.0)
    survival_rate: Mapped[float] = mapped_column(Float, default=1.0)
    feature_contributions_json: Mapped[dict[str, float]] = mapped_column(JSON, default=dict)

    # Indicative activity & expert review status
    activity_class: Mapped[str] = mapped_column(String(32), default="unknown")
    review_status: Mapped[str] = mapped_column(String(32), default="candidate")
    proposed_status: Mapped[str | None] = mapped_column(String(32), nullable=True)
    reviewer_notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    explanation_en: Mapped[str] = mapped_column(Text, nullable=False)
    explanation_gu: Mapped[str] = mapped_column(Text, nullable=False)
    matched_ref_name: Mapped[str | None] = mapped_column(String(160), nullable=True)
    is_archived: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)

    run: Mapped["PipelineRun"] = relationship(back_populates="candidates")


class BlindSpotZone(Base):
    """Detectability insufficiency polygon where satellite observation is degraded."""

    __tablename__ = "blind_spot_zones"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    run_id: Mapped[str] = mapped_column(ForeignKey("pipeline_runs.id", ondelete="CASCADE"), index=True)
    reason_code: Mapped[str] = mapped_column(String(48), nullable=False)
    reason_label: Mapped[str] = mapped_column(String(160), nullable=False)
    severity: Mapped[float] = mapped_column(Float, nullable=False)
    area_km2: Mapped[float] = mapped_column(Float, nullable=False)
    geometry_json: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False)
    recommendation_hint: Mapped[str] = mapped_column(Text, nullable=False)

    run: Mapped["PipelineRun"] = relationship(back_populates="blind_spots")


class InfrastructureSite(Base):
    """Critical infrastructure site for proximity screening."""

    __tablename__ = "infrastructure_sites"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    dataset_id: Mapped[str] = mapped_column(String(64), index=True)
    name: Mapped[str] = mapped_column(String(160), nullable=False)
    category: Mapped[str] = mapped_column(String(64), nullable=False)
    lat: Mapped[float] = mapped_column(Float, nullable=False)
    lon: Mapped[float] = mapped_column(Float, nullable=False)
    importance_tier: Mapped[str] = mapped_column(String(32), default="Critical")
    metadata_json: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)


class Recommendation(Base):
    """Next Best Look prioritized ISR field/sensor investigation target."""

    __tablename__ = "recommendations"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    run_id: Mapped[str] = mapped_column(ForeignKey("pipeline_runs.id", ondelete="CASCADE"), index=True)
    rank: Mapped[int] = mapped_column(Integer, nullable=False)
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    candidate_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    blind_spot_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    site_name: Mapped[str | None] = mapped_column(String(160), nullable=True)
    lat: Mapped[float] = mapped_column(Float, nullable=False)
    lon: Mapped[float] = mapped_column(Float, nullable=False)
    eig_score: Mapped[float] = mapped_column(Float, nullable=False)
    suggested_method: Mapped[str] = mapped_column(String(120), nullable=False)
    effort_tier: Mapped[str] = mapped_column(String(32), nullable=False)
    rationale: Mapped[str] = mapped_column(Text, nullable=False)

    run: Mapped["PipelineRun"] = relationship(back_populates="recommendations")


class ProvenanceLedgerEntry(Base):
    """Tamper-evident SHA-256 hash-chained audit trail of all detections and expert edits."""

    __tablename__ = "provenance_ledger"

    seq_index: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    entry_id: Mapped[str] = mapped_column(String(64), unique=True, nullable=False)
    run_id: Mapped[str] = mapped_column(String(64), index=True)
    candidate_id: Mapped[str | None] = mapped_column(String(64), index=True, nullable=True)
    actor_name: Mapped[str] = mapped_column(String(120), nullable=False)
    actor_role: Mapped[str] = mapped_column(String(32), nullable=False)
    action: Mapped[str] = mapped_column(String(64), nullable=False)
    before_state_json: Mapped[dict[str, Any] | None] = mapped_column(JSON, nullable=True)
    after_state_json: Mapped[dict[str, Any] | None] = mapped_column(JSON, nullable=True)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    timestamp_iso: Mapped[str] = mapped_column(String(64), nullable=False)
    prev_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    entry_hash: Mapped[str] = mapped_column(String(64), nullable=False)
