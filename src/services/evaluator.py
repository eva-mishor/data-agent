"""Model evaluation service: runs predictions and computes per-category metrics."""

from __future__ import annotations

import logging
import time
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.stats import entropy as scipy_entropy

from src.config import AgentConfig
from src.interfaces import validate_prediction_output
from src.models.catalog import DataCatalog
from src.models.evaluation import AggregateMetrics, CategoryMetrics, EvaluationRun

logger = logging.getLogger(__name__)


def evaluate_model(
    model: object,
    config: AgentConfig,
    catalog: DataCatalog,
) -> EvaluationRun:
    """Evaluate a model against a dataset, computing per-category metrics.

    Args:
        model: A ProbabilityPredictor-compatible callable.
        config: Agent configuration.
        catalog: Data catalog for category grouping.

    Returns:
        An EvaluationRun with aggregate and per-category metrics.

    Raises:
        ValueError: If model outputs are malformed (exit code 2 scenario).
    """
    start = time.monotonic()

    dataset_path = Path(config.dataset.path)
    logger.info(
        "Loading evaluation dataset",
        extra={
            "operation": "load_dataset",
            "identifiers": {"path": str(dataset_path), "format": config.dataset.format},
            "outcome": "started",
        },
    )

    if config.dataset.format == "parquet":
        df = pd.read_parquet(dataset_path, engine="pyarrow")
    else:
        df = pd.read_csv(dataset_path)

    logger.info(
        "Dataset loaded",
        extra={
            "operation": "load_dataset",
            "identifiers": {"path": str(dataset_path)},
            "outcome": "success",
            "record_count": len(df),
            "columns": list(df.columns),
        },
    )

    # Expect columns: features..., category_id, label
    if "category_id" not in df.columns:
        raise ValueError("Dataset must contain a 'category_id' column")
    if "label" not in df.columns:
        raise ValueError("Dataset must contain a 'label' column")

    # Extract feature columns (everything except category_id and label)
    feature_cols = [c for c in df.columns if c not in ("category_id", "label")]
    X = df[feature_cols].values.astype(np.float64)
    labels = df["label"].values

    # Run model predictions
    logger.info(
        "Running model predictions",
        extra={
            "operation": "predict",
            "identifiers": {"model": config.model.path},
            "outcome": "started",
            "n_samples": len(X),
        },
    )

    try:
        probas = model(X)
    except Exception as exc:
        raise ValueError(f"Model prediction failed: {exc}") from exc

    if not isinstance(probas, np.ndarray):
        raise ValueError(
            f"Model must return np.ndarray of probabilities, got {type(probas).__name__}. "
            "Ensure the model outputs probability distributions (exit code 2)."
        )

    validate_prediction_output(probas, n_samples=len(X))

    predictions = probas.argmax(axis=1)
    n_classes = probas.shape[1]

    # Compute per-category metrics
    min_samples = config.evaluation.min_category_samples
    category_metrics: list[CategoryMetrics] = []

    for cat in catalog.categories:
        mask = df["category_id"].values == cat.category_id
        cat_count = int(mask.sum())

        if cat_count == 0:
            category_metrics.append(CategoryMetrics(
                category_id=cat.category_id,
                sample_count=0,
                mean_confidence=0.0,
                mean_entropy=0.0,
                accuracy=0.0,
                is_reliable=False,
            ))
            continue

        cat_probas = probas[mask]
        cat_labels = labels[mask]
        cat_preds = predictions[mask]

        mean_conf = float(cat_probas.max(axis=1).mean())
        mean_ent = float(np.mean([scipy_entropy(row) for row in cat_probas]))
        accuracy = float((cat_preds == cat_labels).mean())
        is_reliable = cat_count >= min_samples

        if not is_reliable:
            logger.warning(
                f"Category {cat.category_id!r} has {cat_count} samples "
                f"(< {min_samples} minimum), metrics may be unreliable",
                extra={
                    "operation": "evaluate_category",
                    "identifiers": {"category_id": cat.category_id},
                    "outcome": "unreliable",
                    "sample_count": cat_count,
                    "min_required": min_samples,
                },
            )

        category_metrics.append(CategoryMetrics(
            category_id=cat.category_id,
            sample_count=cat_count,
            mean_confidence=round(mean_conf, 6),
            mean_entropy=round(mean_ent, 6),
            accuracy=round(accuracy, 6),
            is_reliable=is_reliable,
        ))

    # Compute aggregate metrics
    overall_accuracy = float((predictions == labels).mean())
    overall_confidence = float(probas.max(axis=1).mean())
    overall_entropy = float(np.mean([scipy_entropy(row) for row in probas]))

    aggregate = AggregateMetrics(
        total_samples=len(X),
        overall_accuracy=round(overall_accuracy, 6),
        mean_confidence=round(overall_confidence, 6),
        mean_entropy=round(overall_entropy, 6),
    )

    duration = time.monotonic() - start

    logger.info(
        "Evaluation complete",
        extra={
            "operation": "evaluate_model",
            "identifiers": {"model": config.model.path, "dataset": str(dataset_path)},
            "outcome": "success",
            "duration_seconds": round(duration, 3),
            "total_samples": len(X),
            "category_count": len(category_metrics),
            "overall_accuracy": aggregate.overall_accuracy,
        },
    )

    return EvaluationRun(
        model_reference=config.model.path,
        dataset_reference=str(dataset_path),
        n_classes=n_classes,
        aggregate_metrics=aggregate,
        category_metrics=category_metrics,
    )
