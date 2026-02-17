"""Manifest builder service: generates acquisition manifests from weakness reports."""

from __future__ import annotations

import logging
import math
import random

from src.config import ExplorationConfig
from src.models.catalog import DataCatalog
from src.models.inventory import DataInventory
from src.models.manifest import AcquisitionManifest, ManifestEntry
from src.models.weakness import WeaknessReport

logger = logging.getLogger(__name__)

# Default quantity per exploitation entry when no inventory gap data is available
DEFAULT_EXPLOITATION_QUANTITY = 1000
# Default quantity per exploration entry
DEFAULT_EXPLORATION_QUANTITY = 500


def build_manifest(
    weakness_report: WeaknessReport,
    catalog: DataCatalog,
    inventory: DataInventory,
    exploration_config: ExplorationConfig,
    iteration: int = 1,
) -> AcquisitionManifest:
    """Build an acquisition manifest from a weakness report.

    Logic:
      1. Select exploitation entries from weakness categories (is_weakness=True),
         ordered by weakness_score descending. Quantities based on inventory gaps.
      2. Calculate exploration count = ceil(total_exploitation * tax_rate), min 1
         if catalog has 2+ non-weakness categories.
      3. Randomly select exploration categories from non-weakness categories.
      4. Tag entries, order exploitation by business priority.

    Args:
        weakness_report: The weakness analysis to base acquisition on.
        catalog: Data catalog with category info.
        inventory: Current data holdings.
        exploration_config: Exploration tax configuration.
        iteration: Current loop iteration number.

    Returns:
        AcquisitionManifest with exploitation and exploration entries.
    """
    # Build lookups
    category_map = {c.category_id: c for c in catalog.categories}

    # 1. Exploitation entries: weakness categories ordered by score
    weakness_entries = [e for e in weakness_report.entries if e.is_weakness]

    if not weakness_entries:
        logger.warning(
            "No weakness categories found. Manifest will contain only exploration entries.",
            extra={
                "operation": "build_manifest",
                "identifiers": {"report_id": weakness_report.report_id},
                "outcome": "no_weaknesses",
            },
        )

    exploitation_entries: list[ManifestEntry] = []
    for we in weakness_entries:
        cat = category_map[we.category_id]
        current_count = inventory.entries.get(we.category_id, 0)
        # Quantity: inversely proportional to current holdings, scaled by weakness
        quantity = max(DEFAULT_EXPLOITATION_QUANTITY, DEFAULT_EXPLOITATION_QUANTITY * 2 - current_count // 10)
        exploitation_entries.append(ManifestEntry(
            category_id=we.category_id,
            category_name=cat.name,
            quantity=quantity,
            entry_type="exploitation",
            rationale=f"Weakness score {we.weakness_score:.4f}: "
                      f"confidence_signal={we.confidence_signal:.3f}, "
                      f"entropy_signal={we.entropy_signal:.3f}, "
                      f"priority_signal={we.priority_signal:.3f}",
            source_weakness_score=we.weakness_score,
            priority_rank=cat.priority_rank,
        ))

    # Sort exploitation entries by business priority
    exploitation_entries.sort(key=lambda e: e.priority_rank)

    # 2. Exploration entries
    non_weakness_ids = [
        e.category_id for e in weakness_report.entries
        if not e.is_weakness and e.category_id in category_map
    ]

    exploration_entries: list[ManifestEntry] = []

    if len(weakness_entries) == len(weakness_report.entries):
        # All categories are weaknesses — no exploration possible
        logger.warning(
            "All categories are flagged as weaknesses. No exploration entries will be generated.",
            extra={
                "operation": "build_manifest",
                "identifiers": {"report_id": weakness_report.report_id},
                "outcome": "all_weaknesses",
            },
        )
    elif len(non_weakness_ids) >= 1 and len(exploitation_entries) > 0:
        # Calculate exploration count: ceil(total_exploitation * tax_rate), minimum 1
        exploration_count = max(1, math.ceil(len(exploitation_entries) * exploration_config.tax_rate))
        exploration_count = min(exploration_count, len(non_weakness_ids))

        selected = random.sample(non_weakness_ids, exploration_count)
        for cat_id in selected:
            cat = category_map[cat_id]
            exploration_entries.append(ManifestEntry(
                category_id=cat_id,
                category_name=cat.name,
                quantity=DEFAULT_EXPLORATION_QUANTITY,
                entry_type="exploration",
                rationale=f"Exploration tax ({exploration_config.tax_rate:.0%}): "
                          f"random selection from non-weakness categories",
                source_weakness_score=None,
                priority_rank=cat.priority_rank,
            ))

    all_entries = exploitation_entries + exploration_entries

    if not all_entries:
        # Edge case: no weaknesses and no exploitable categories
        # Use business priority to select at least one category
        logger.warning(
            "No exploitation or exploration entries. Selecting top-priority category as fallback.",
            extra={
                "operation": "build_manifest",
                "identifiers": {"report_id": weakness_report.report_id},
                "outcome": "fallback",
            },
        )
        top_cat = catalog.categories[0]  # highest priority
        all_entries = [ManifestEntry(
            category_id=top_cat.category_id,
            category_name=top_cat.name,
            quantity=DEFAULT_EXPLOITATION_QUANTITY,
            entry_type="exploitation",
            rationale="Fallback: no weaknesses detected, selecting highest-priority category",
            source_weakness_score=None,
            priority_rank=top_cat.priority_rank,
        )]

    manifest = AcquisitionManifest(
        iteration=iteration,
        evaluation_run_id=weakness_report.evaluation_run_id,
        entries=all_entries,
    )

    logger.info(
        "Manifest built",
        extra={
            "operation": "build_manifest",
            "identifiers": {
                "manifest_id": manifest.manifest_id,
                "report_id": weakness_report.report_id,
            },
            "outcome": "success",
            "total_entries": manifest.summary["total_entries"],
            "exploration_count": manifest.summary["exploration_count"],
            "exploitation_count": manifest.summary["total_entries"] - manifest.summary["exploration_count"],
        },
    )

    return manifest
