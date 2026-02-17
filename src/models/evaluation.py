"""EvaluationRun, CategoryMetrics, and AggregateMetrics models."""

from __future__ import annotations

import uuid
from datetime import datetime, timezone

from pydantic import BaseModel, Field


class CategoryMetrics(BaseModel, frozen=True):
    category_id: str
    sample_count: int = Field(ge=0)
    mean_confidence: float = Field(ge=0, le=1)
    mean_entropy: float = Field(ge=0)
    accuracy: float = Field(ge=0, le=1)
    is_reliable: bool


class AggregateMetrics(BaseModel, frozen=True):
    total_samples: int = Field(ge=0)
    overall_accuracy: float = Field(ge=0, le=1)
    mean_confidence: float = Field(ge=0, le=1)
    mean_entropy: float = Field(ge=0)


class EvaluationRun(BaseModel, frozen=True):
    run_id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    timestamp: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    model_reference: str
    dataset_reference: str
    n_classes: int = Field(ge=2)
    aggregate_metrics: AggregateMetrics
    category_metrics: list[CategoryMetrics]
