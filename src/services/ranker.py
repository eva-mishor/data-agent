"""Weakness ranking service: computes composite scores and ranks categories."""

from __future__ import annotations

import logging
import math

from src.config import ScoringConfig
from src.models.catalog import DataCatalog
from src.models.evaluation import EvaluationRun
from src.models.weakness import WeaknessEntry, WeaknessReport

logger = logging.getLogger(__name__)

DEFAULT_WEAKNESS_THRESHOLD = 0.5


def rank_weaknesses(
    evaluation_run: EvaluationRun,
    catalog: DataCatalog,
    scoring_config: ScoringConfig,
    weakness_threshold: float = DEFAULT_WEAKNESS_THRESHOLD,
) -> WeaknessReport:
    """Rank categories by weakness severity using a composite score.

    Formula per R2:
        weakness_score = w_conf * (1 - confidence) + w_ent * (entropy / max_entropy) + w_prior * priority_weight

    Args:
        evaluation_run: Completed evaluation with per-category metrics.
        catalog: Data catalog with priority ranks.
        scoring_config: Weights for the composite score.
        weakness_threshold: Score above which a category is flagged as a weakness.

    Returns:
        WeaknessReport with entries sorted by descending weakness_score.
    """
    n_categories = len(catalog.categories)
    max_entropy = math.log(evaluation_run.n_classes) if evaluation_run.n_classes > 1 else 1.0

    # Build metrics lookup
    metrics_map = {m.category_id: m for m in evaluation_run.category_metrics}

    entries: list[WeaknessEntry] = []

    all_unreliable = all(
        not metrics_map.get(c.category_id) or not metrics_map[c.category_id].is_reliable
        for c in catalog.categories
    )

    if all_unreliable:
        logger.warning(
            "All categories are unreliable (cold start). Using business priority as primary signal.",
            extra={
                "operation": "rank_weaknesses",
                "identifiers": {"run_id": evaluation_run.run_id},
                "outcome": "cold_start",
            },
        )

    for cat in catalog.categories:
        cat_metrics = metrics_map.get(cat.category_id)

        if cat_metrics is None or cat_metrics.sample_count == 0:
            # No data for this category — use priority as primary signal
            priority_signal = (n_categories - cat.priority_rank + 1) / n_categories
            entries.append(WeaknessEntry(
                category_id=cat.category_id,
                weakness_score=round(priority_signal, 6),
                confidence_signal=1.0,
                entropy_signal=1.0,
                priority_signal=round(priority_signal, 6),
                is_weakness=priority_signal >= weakness_threshold,
            ))
            continue

        confidence_signal = 1.0 - cat_metrics.mean_confidence
        entropy_signal = cat_metrics.mean_entropy / max_entropy if max_entropy > 0 else 0.0
        priority_signal = (n_categories - cat.priority_rank + 1) / n_categories

        # Clamp signals to [0, 1]
        confidence_signal = max(0.0, min(1.0, confidence_signal))
        entropy_signal = max(0.0, min(1.0, entropy_signal))
        priority_signal = max(0.0, min(1.0, priority_signal))

        if all_unreliable:
            # Cold start: business priority is primary signal
            weakness_score = priority_signal
        else:
            weakness_score = (
                scoring_config.confidence_weight * confidence_signal
                + scoring_config.entropy_weight * entropy_signal
                + scoring_config.priority_weight * priority_signal
            )

        weakness_score = max(0.0, min(1.0, round(weakness_score, 6)))

        entries.append(WeaknessEntry(
            category_id=cat.category_id,
            weakness_score=weakness_score,
            confidence_signal=round(confidence_signal, 6),
            entropy_signal=round(entropy_signal, 6),
            priority_signal=round(priority_signal, 6),
            is_weakness=weakness_score >= weakness_threshold,
        ))

    # Sort by descending weakness score
    entries.sort(key=lambda e: e.weakness_score, reverse=True)

    # Check for uniform performance (no significant weaknesses)
    if not any(e.is_weakness for e in entries):
        logger.info(
            "No significant weaknesses found — model performance is relatively uniform.",
            extra={
                "operation": "rank_weaknesses",
                "identifiers": {"run_id": evaluation_run.run_id},
                "outcome": "no_weaknesses",
            },
        )

    report = WeaknessReport(
        evaluation_run_id=evaluation_run.run_id,
        ranking_weights={
            "confidence": scoring_config.confidence_weight,
            "entropy": scoring_config.entropy_weight,
            "priority": scoring_config.priority_weight,
        },
        entries=entries,
    )

    logger.info(
        "Weakness ranking complete",
        extra={
            "operation": "rank_weaknesses",
            "identifiers": {"run_id": evaluation_run.run_id, "report_id": report.report_id},
            "outcome": "success",
            "total_categories": len(entries),
            "weakness_count": sum(1 for e in entries if e.is_weakness),
        },
    )

    return report
