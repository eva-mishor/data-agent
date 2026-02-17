"""CompositionReport and CompositionEntry models."""

from __future__ import annotations

import uuid
from datetime import datetime, timezone
from pathlib import Path

from pydantic import BaseModel, Field


class CompositionEntry(BaseModel, frozen=True):
    category_id: str
    record_count: int = Field(ge=0)
    percentage: float = Field(ge=0, le=1)
    delta_count: int = 0
    delta_pct: float = 0.0


class CompositionReport(BaseModel, frozen=True):
    report_id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    iteration: int = Field(ge=1)
    timestamp: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    total_records: int = Field(ge=0)
    entries: list[CompositionEntry]
    skew_flags: list[str] = Field(default_factory=list)
    skew_threshold: float = Field(gt=0, lt=1)

    def to_json(self, path: Path) -> None:
        """Serialize report to JSON file."""
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(self.model_dump_json(indent=2))

    def to_console_summary(self) -> str:
        """Human-readable summary."""
        lines = [
            f"Composition Report ({self.report_id})",
            f"Iteration: {self.iteration}",
            f"Total records: {self.total_records}",
            f"Skew threshold: {self.skew_threshold:.0%}",
            f"Skew flags: {self.skew_flags if self.skew_flags else 'none'}",
            "",
            f"{'Category':<25} {'Count':>8} {'Pct':>8} {'Delta':>8} {'DeltaPct':>10}",
            "-" * 63,
        ]
        for e in self.entries:
            lines.append(
                f"{e.category_id:<25} {e.record_count:>8} "
                f"{e.percentage:>7.1%} {e.delta_count:>+8} {e.delta_pct:>+9.1%}"
            )
        return "\n".join(lines)
