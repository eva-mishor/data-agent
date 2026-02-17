"""Pydantic configuration models loaded from TOML."""

from __future__ import annotations

import tomllib
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, Field, model_validator


class ModelConfig(BaseModel, frozen=True):
    path: str


class DatasetConfig(BaseModel, frozen=True):
    path: str
    format: Literal["csv", "parquet"] = "csv"


class CatalogConfig(BaseModel, frozen=True):
    path: str


class InventoryConfig(BaseModel, frozen=True):
    path: str


class OutputConfig(BaseModel, frozen=True):
    dir: str
    log_file: str = "agent.log"


class ScoringConfig(BaseModel, frozen=True):
    confidence_weight: float = Field(default=0.50, gt=0)
    entropy_weight: float = Field(default=0.30, gt=0)
    priority_weight: float = Field(default=0.20, gt=0)

    @model_validator(mode="after")
    def _weights_sum_to_one(self) -> ScoringConfig:
        total = self.confidence_weight + self.entropy_weight + self.priority_weight
        if abs(total - 1.0) > 1e-6:
            raise ValueError(
                f"Scoring weights must sum to 1.0, got {total:.6f} "
                f"(confidence={self.confidence_weight}, "
                f"entropy={self.entropy_weight}, "
                f"priority={self.priority_weight})"
            )
        return self


class ExplorationConfig(BaseModel, frozen=True):
    tax_rate: float = Field(default=0.10, gt=0, lt=1)


class LoopConfig(BaseModel, frozen=True):
    max_iterations: int = Field(default=10)
    performance_threshold: float = Field(default=0.90)
    plateau_window: int = Field(default=3)
    plateau_min_improvement: float = Field(default=0.01)


class CompositionConfig(BaseModel, frozen=True):
    skew_threshold: float = Field(default=0.40, gt=0, lt=1)


class EvaluationConfig(BaseModel, frozen=True):
    min_category_samples: int = Field(default=30, gt=0)


class AgentConfig(BaseModel, frozen=True):
    model: ModelConfig
    dataset: DatasetConfig
    catalog: CatalogConfig
    inventory: InventoryConfig
    output: OutputConfig
    scoring: ScoringConfig = ScoringConfig()
    exploration: ExplorationConfig = ExplorationConfig()
    loop: LoopConfig = LoopConfig()
    composition: CompositionConfig = CompositionConfig()
    evaluation: EvaluationConfig = EvaluationConfig()


def load_config(path: Path) -> AgentConfig:
    """Load and validate agent configuration from a TOML file.

    Args:
        path: Path to the TOML configuration file.

    Returns:
        Validated AgentConfig instance.

    Raises:
        FileNotFoundError: If the config file does not exist.
        pydantic.ValidationError: If the config fails validation.
    """
    with open(path, "rb") as f:
        raw = tomllib.load(f)
    return AgentConfig.model_validate(raw)
