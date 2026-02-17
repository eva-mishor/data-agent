"""AcquisitionManifest and ManifestEntry models."""

from __future__ import annotations

import json
import logging
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional

from pydantic import BaseModel, Field, computed_field

logger = logging.getLogger(__name__)

# Path to manifest JSON Schema (relative to repo root)
_SCHEMA_PATH = Path(__file__).resolve().parent.parent.parent / "specs" / "001-active-learning-agent" / "contracts" / "manifest-schema.json"


class ManifestEntry(BaseModel, frozen=True):
    category_id: str
    category_name: str
    quantity: int = Field(gt=0)
    entry_type: str  # "exploitation" or "exploration"
    rationale: str
    source_weakness_score: Optional[float] = Field(default=None, ge=0, le=1)
    priority_rank: int = Field(ge=1)


class AcquisitionManifest(BaseModel, frozen=True):
    manifest_id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    iteration: int = Field(ge=1)
    timestamp: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    evaluation_run_id: str
    entries: list[ManifestEntry] = Field(min_length=1)
    approval_status: str = "pending"  # "pending" | "approved" | "rejected"

    @computed_field  # type: ignore[prop-decorator]
    @property
    def summary(self) -> dict[str, int | float]:
        total = len(self.entries)
        exploration = sum(1 for e in self.entries if e.entry_type == "exploration")
        return {
            "total_entries": total,
            "exploration_count": exploration,
            "exploration_pct": round(exploration / total, 4) if total > 0 else 0.0,
        }

    def to_json(self, path: Path, validate_schema: bool = True) -> None:
        """Serialize manifest to JSON file, optionally validating against JSON Schema."""
        path.parent.mkdir(parents=True, exist_ok=True)
        data = json.loads(self.model_dump_json())

        if validate_schema and _SCHEMA_PATH.is_file():
            try:
                import jsonschema
                schema = json.loads(_SCHEMA_PATH.read_text())
                jsonschema.validate(data, schema)
            except ImportError:
                logger.debug("jsonschema not installed, skipping schema validation")
            except jsonschema.ValidationError as exc:
                logger.warning(f"Manifest failed JSON Schema validation: {exc.message}")

        path.write_text(json.dumps(data, indent=2, default=str))

    def to_console_summary(self) -> str:
        """Human-readable summary for review."""
        s = self.summary
        lines = [
            f"Acquisition Manifest ({self.manifest_id})",
            f"Iteration: {self.iteration}",
            f"Evaluation Run: {self.evaluation_run_id}",
            f"Status: {self.approval_status}",
            f"Total entries: {s['total_entries']}",
            f"Exploration entries: {s['exploration_count']} ({s['exploration_pct']:.1%})",
            "",
            f"{'Category':<25} {'Type':<14} {'Qty':>6} {'Score':>8} {'Rank':>5}",
            "-" * 62,
        ]
        for e in self.entries:
            score_str = f"{e.source_weakness_score:.4f}" if e.source_weakness_score is not None else "N/A"
            lines.append(
                f"{e.category_id:<25} {e.entry_type:<14} {e.quantity:>6} "
                f"{score_str:>8} {e.priority_rank:>5}"
            )
        return "\n".join(lines)
