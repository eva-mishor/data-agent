"""DataInventory model with CSV loading and catalog validation."""

from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path

import pandas as pd
from pydantic import BaseModel, Field

from src.models.catalog import DataCatalog


class DataInventory(BaseModel, frozen=True):
    inventory_id: str
    entries: dict[str, int]
    last_updated: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))


def load_inventory(path: Path, catalog: DataCatalog) -> DataInventory:
    """Load a DataInventory from CSV and validate against a catalog.

    Expected CSV columns: ``category_id``, ``record_count``.

    Args:
        path: Path to the inventory CSV file.
        catalog: DataCatalog whose category_ids are the allowed set.

    Returns:
        Validated DataInventory instance.

    Raises:
        FileNotFoundError: If the CSV does not exist.
        ValueError: If category_ids are unknown or record_counts are negative.
    """
    df = pd.read_csv(path)

    required_cols = {"category_id", "record_count"}
    missing = required_cols - set(df.columns)
    if missing:
        raise ValueError(f"Inventory CSV missing required columns: {sorted(missing)}")

    catalog_ids = {c.category_id for c in catalog.categories}
    unknown = set(df["category_id"]) - catalog_ids
    if unknown:
        raise ValueError(
            f"Inventory contains category_ids not in catalog: {sorted(unknown)}"
        )

    negative = df[df["record_count"] < 0]
    if not negative.empty:
        bad = dict(zip(negative["category_id"], negative["record_count"], strict=True))
        raise ValueError(f"Record counts must be >= 0, got negative values: {bad}")

    entries = dict(zip(df["category_id"], df["record_count"].astype(int), strict=True))
    return DataInventory(
        inventory_id=path.stem,
        entries=entries,
    )
