"""WeaknessReport and WeaknessEntry models."""

from __future__ import annotations

import uuid
from pathlib import Path

from pydantic import BaseModel, Field


class WeaknessEntry(BaseModel, frozen=True):
    category_id: str
    weakness_score: float = Field(ge=0, le=1)
    confidence_signal: float = Field(ge=0, le=1)
    entropy_signal: float = Field(ge=0, le=1)
    priority_signal: float = Field(ge=0, le=1)
    is_weakness: bool


class WeaknessReport(BaseModel, frozen=True):
    report_id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    evaluation_run_id: str
    ranking_weights: dict[str, float]
    entries: list[WeaknessEntry]

    def to_json(self, path: Path) -> None:
        """Serialize report to JSON file."""
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(self.model_dump_json(indent=2))

    def to_console_summary(self, top_n: int = 10) -> str:
        """Human-readable summary of weakness report."""
        lines = [
            f"Weakness Report ({self.report_id})",
            f"Evaluation Run: {self.evaluation_run_id}",
            f"Weights: {self.ranking_weights}",
            f"Total categories: {len(self.entries)}",
            "",
        ]

        weakness_entries = [e for e in self.entries if e.is_weakness]
        lines.append(f"Weakness categories: {len(weakness_entries)}")
        lines.append("")

        display = self.entries[:top_n]
        if display:
            lines.append(f"{'Category':<30} {'Score':>8} {'Conf':>8} {'Entr':>8} {'Prio':>8} {'Weak?':>6}")
            lines.append("-" * 78)
            for e in display:
                weak_flag = "YES" if e.is_weakness else "no"
                lines.append(
                    f"{e.category_id:<30} {e.weakness_score:>8.4f} "
                    f"{e.confidence_signal:>8.4f} {e.entropy_signal:>8.4f} "
                    f"{e.priority_signal:>8.4f} {weak_flag:>6}"
                )

        if len(self.entries) > top_n:
            lines.append(f"... and {len(self.entries) - top_n} more categories")

        return "\n".join(lines)
