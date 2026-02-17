"""ImprovementLoop state model."""

from __future__ import annotations

import uuid
from enum import Enum

from pydantic import BaseModel, Field

from src.models.evaluation import AggregateMetrics


class LoopStatus(str, Enum):
    RUNNING = "running"
    STOPPED_THRESHOLD = "stopped_threshold"
    STOPPED_MAX_ITER = "stopped_max_iter"
    STOPPED_PLATEAU = "stopped_plateau"
    STOPPED_ERROR = "stopped_error"


class ImprovementLoop(BaseModel):
    loop_id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    status: LoopStatus = LoopStatus.RUNNING
    current_iteration: int = Field(default=0, ge=0)
    max_iterations: int = Field(gt=0)
    performance_threshold: float = Field(ge=0, le=1)
    plateau_window: int = Field(gt=0)
    plateau_min_improvement: float = Field(gt=0)
    performance_history: list[AggregateMetrics] = Field(default_factory=list)
    manifest_history: list[str] = Field(default_factory=list)

    def is_plateau(self) -> bool:
        """Check if performance has plateaued over the configured window."""
        if len(self.performance_history) < self.plateau_window + 1:
            return False

        recent = self.performance_history[-self.plateau_window:]
        previous = self.performance_history[-(self.plateau_window + 1)]

        # Check if all recent iterations show less than min_improvement over the baseline
        for metrics in recent:
            improvement = metrics.overall_accuracy - previous.overall_accuracy
            if improvement >= self.plateau_min_improvement:
                return False

        return True

    def should_stop(self) -> LoopStatus | None:
        """Check all stop conditions. Returns the stop reason or None to continue."""
        if self.current_iteration >= self.max_iterations:
            return LoopStatus.STOPPED_MAX_ITER

        if self.performance_history:
            latest = self.performance_history[-1]
            if latest.overall_accuracy >= self.performance_threshold:
                return LoopStatus.STOPPED_THRESHOLD

        if self.is_plateau():
            return LoopStatus.STOPPED_PLATEAU

        return None
