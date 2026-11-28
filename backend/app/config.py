"""Application configuration, paths, and YAML scoring configuration loader."""

from __future__ import annotations

import os
from functools import lru_cache
from pathlib import Path
from typing import Any

import yaml
from pydantic import BaseModel, Field

BACKEND_DIR = Path(__file__).resolve().parent.parent
PROJECT_ROOT = BACKEND_DIR.parent
DATA_DIR = Path(os.getenv("LINEAMENTIQ_DATA_DIR", str(BACKEND_DIR / "data")))
CONFIG_PATH = Path(
    os.getenv("LINEAMENTIQ_WEIGHTS_PATH", str(BACKEND_DIR / "config" / "scoring_weights.yaml"))
)
DB_PATH = Path(os.getenv("LINEAMENTIQ_DB_PATH", str(DATA_DIR / "lineamentiq.db")))

DEFAULT_KACHCHH_BBOX: list[float] = [69.35, 23.05, 70.45, 23.75]
DEFAULT_TARGET_CRS = "EPSG:32642"  # WGS 84 / UTM Zone 42N covering Kachchh, Gujarat
DEFAULT_PIXEL_SIZE_M = 250.0


class ScoringConfig(BaseModel):
    """Typed YAML scoring & threshold configuration."""

    version: str = "1.0.0"
    weights: dict[str, float] = Field(default_factory=dict)
    penalties: dict[str, float] = Field(default_factory=dict)
    thresholds: dict[str, float] = Field(default_factory=dict)
    blind_spot: dict[str, float] = Field(default_factory=dict)
    uncertainty: dict[str, float] = Field(default_factory=dict)


@lru_cache(maxsize=1)
def get_scoring_config() -> ScoringConfig:
    """Load default scoring weights and thresholds from YAML."""
    with CONFIG_PATH.open("r", encoding="utf-8") as fh:
        raw: dict[str, Any] = yaml.safe_load(fh) or {}
    return ScoringConfig(**raw)


def ensure_directories() -> None:
    """Ensure runtime data directories exist."""
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    (DATA_DIR / "datasets").mkdir(parents=True, exist_ok=True)
    (DATA_DIR / "runs").mkdir(parents=True, exist_ok=True)
    (DATA_DIR / "uploads").mkdir(parents=True, exist_ok=True)
    (DATA_DIR / "exports").mkdir(parents=True, exist_ok=True)
