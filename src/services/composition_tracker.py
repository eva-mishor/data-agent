"""Composition tracking service: monitors dataset composition across iterations."""

from __future__ import annotations

import logging

from src.models.catalog import DataCatalog
from src.models.composition import CompositionEntry, CompositionReport
from src.models.inventory import DataInventory

logger = logging.getLogger(__name__)


def track_composition(
    inventory: DataInventory,
    catalog: DataCatalog,
    previous_report: CompositionReport | None,
    skew_threshold: float,
    iteration: int,
) -> CompositionReport:
    """Compute per-category composition and flag skew.

    Args:
        inventory: Current data inventory.
        catalog: Data catalog for category enumeration.
        previous_report: Previous composition report for computing deltas.
        skew_threshold: Flag categories exceeding this fraction of total.
        iteration: Current loop iteration number.

    Returns:
        CompositionReport with per-category entries and skew flags.
    """
    total = sum(inventory.entries.get(c.category_id, 0) for c in catalog.categories)

    # Build previous entries lookup
    prev_map: dict[str, CompositionEntry] = {}
    if previous_report:
        prev_map = {e.category_id: e for e in previous_report.entries}

    entries: list[CompositionEntry] = []
    skew_flags: list[str] = []

    for cat in catalog.categories:
        count = inventory.entries.get(cat.category_id, 0)
        pct = count / total if total > 0 else 0.0

        prev = prev_map.get(cat.category_id)
        delta_count = count - prev.record_count if prev else 0
        delta_pct = pct - prev.percentage if prev else 0.0

        if pct > skew_threshold:
            skew_flags.append(cat.category_id)

        entries.append(CompositionEntry(
            category_id=cat.category_id,
            record_count=count,
            percentage=round(pct, 6),
            delta_count=delta_count,
            delta_pct=round(delta_pct, 6),
        ))

    report = CompositionReport(
        iteration=iteration,
        total_records=total,
        entries=entries,
        skew_flags=skew_flags,
        skew_threshold=skew_threshold,
    )

    if skew_flags:
        logger.warning(
            f"Composition skew detected: {skew_flags} exceed {skew_threshold:.0%} threshold",
            extra={
                "operation": "track_composition",
                "identifiers": {"report_id": report.report_id, "iteration": iteration},
                "outcome": "skew_detected",
                "skew_flags": skew_flags,
            },
        )

    logger.info(
        "Composition tracked",
        extra={
            "operation": "track_composition",
            "identifiers": {"report_id": report.report_id, "iteration": iteration},
            "outcome": "success",
            "total_records": total,
            "category_count": len(entries),
        },
    )

    return report
