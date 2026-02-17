"""DataCatalog and DataCategory models with TOML loading."""

from __future__ import annotations

import tomllib
from datetime import datetime, timezone
from pathlib import Path

from pydantic import BaseModel, Field, model_validator


class DataCategory(BaseModel, frozen=True):
    category_id: str
    name: str
    priority_rank: int = Field(ge=1)
    description: str = ""


class DataCatalog(BaseModel, frozen=True):
    catalog_id: str
    categories: list[DataCategory] = Field(min_length=1)
    version_timestamp: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))

    @model_validator(mode="after")
    def _validate_priority_ranks(self) -> DataCatalog:
        ranks = sorted(c.priority_rank for c in self.categories)
        expected = list(range(1, len(self.categories) + 1))
        if ranks != expected:
            raise ValueError(
                f"Priority ranks must be unique and contiguous from 1..{len(self.categories)}, "
                f"got {ranks}"
            )
        return self


def load_catalog(path: Path) -> DataCatalog:
    """Load a DataCatalog from a TOML file.

    Expected TOML format::

        [[categories]]
        category_id = "financial"
        name = "Financial Services"
        priority_rank = 1
        description = "Banking and financial transaction data"

    The ``catalog_id`` is auto-generated from the filename (stem).

    Args:
        path: Path to the TOML catalog file.

    Returns:
        Validated DataCatalog instance.

    Raises:
        FileNotFoundError: If the file does not exist.
        pydantic.ValidationError: If the catalog fails validation.
    """
    with open(path, "rb") as f:
        raw = tomllib.load(f)

    raw["catalog_id"] = path.stem
    return DataCatalog.model_validate(raw)
