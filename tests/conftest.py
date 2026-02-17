"""Shared test fixtures for data-agent."""

from __future__ import annotations

import csv
from pathlib import Path

import numpy as np
import pytest

from src.models.catalog import DataCatalog, DataCategory


class MockPredictor:
    """A mock model that returns configurable probability predictions."""

    def __init__(self, n_classes: int = 3, confidence: float = 0.8):
        self.n_classes = n_classes
        self.confidence = confidence

    def __call__(self, X: np.ndarray) -> np.ndarray:
        n_samples = X.shape[0]
        probas = np.full((n_samples, self.n_classes), (1 - self.confidence) / (self.n_classes - 1))
        probas[:, 0] = self.confidence
        return probas


class WeakCategoryPredictor:
    """A model that performs poorly on specific categories.

    Categories are determined by the first feature column value (used as index).
    """

    def __init__(self, n_classes: int = 3, weak_categories: dict[str, float] | None = None):
        self.n_classes = n_classes
        self.weak_categories = weak_categories or {}
        self._category_map: dict[str, float] = {}

    def set_category_confidences(self, category_confidences: dict[str, float]) -> None:
        self._category_map = category_confidences

    def __call__(self, X: np.ndarray) -> np.ndarray:
        n_samples = X.shape[0]
        # Default: high confidence on class 0
        probas = np.full((n_samples, self.n_classes), 0.05 / (self.n_classes - 1))
        probas[:, 0] = 0.95
        return probas


@pytest.fixture
def sample_catalog() -> DataCatalog:
    return DataCatalog(
        catalog_id="test-catalog",
        categories=[
            DataCategory(category_id="financial", name="Financial Services", priority_rank=1),
            DataCategory(category_id="healthcare", name="Healthcare", priority_rank=2),
            DataCategory(category_id="retail", name="Retail", priority_rank=3),
        ],
    )


@pytest.fixture
def sample_catalog_path(sample_catalog: DataCatalog, tmp_path: Path) -> Path:
    """Write a TOML catalog file and return its path."""
    path = tmp_path / "catalog.toml"
    lines = []
    for cat in sample_catalog.categories:
        lines.append("[[categories]]")
        lines.append(f'category_id = "{cat.category_id}"')
        lines.append(f'name = "{cat.name}"')
        lines.append(f"priority_rank = {cat.priority_rank}")
        lines.append(f'description = "{cat.description}"')
        lines.append("")
    path.write_text("\n".join(lines))
    return path


@pytest.fixture
def sample_inventory_path(tmp_path: Path) -> Path:
    """Write a CSV inventory file and return its path."""
    path = tmp_path / "inventory.csv"
    with open(path, "w", newline="") as f:
        writer = csv.writer(f)
        writer.writerow(["category_id", "record_count"])
        writer.writerow(["financial", 5000])
        writer.writerow(["healthcare", 3000])
        writer.writerow(["retail", 8000])
    return path


@pytest.fixture
def sample_dataset_path(tmp_path: Path) -> Path:
    """Write a CSV dataset with 3 categories and return its path."""
    path = tmp_path / "eval_dataset.csv"
    rng = np.random.default_rng(42)

    rows = []
    categories = ["financial", "healthcare", "retail"]
    for cat in categories:
        for _ in range(50):
            features = rng.standard_normal(5)
            label = rng.integers(0, 3)
            rows.append([*features, cat, label])

    with open(path, "w", newline="") as f:
        writer = csv.writer(f)
        writer.writerow(["f1", "f2", "f3", "f4", "f5", "category_id", "label"])
        writer.writerows(rows)
    return path


@pytest.fixture
def sample_config_path(
    tmp_path: Path,
    sample_catalog_path: Path,
    sample_inventory_path: Path,
    sample_dataset_path: Path,
) -> Path:
    """Write a TOML config file and return its path."""
    out_dir = tmp_path / "output"
    out_dir.mkdir()

    path = tmp_path / "config.toml"
    path.write_text(f'''[model]
path = "tests.conftest:_dummy_predict"

[dataset]
path = "{sample_dataset_path}"
format = "csv"

[catalog]
path = "{sample_catalog_path}"

[inventory]
path = "{sample_inventory_path}"

[output]
dir = "{out_dir}"
log_file = "agent.log"

[scoring]
confidence_weight = 0.50
entropy_weight = 0.30
priority_weight = 0.20

[evaluation]
min_category_samples = 10
''')
    return path


def _dummy_predict(X: np.ndarray) -> np.ndarray:
    """Module-level callable for config.toml model path."""
    n_samples = X.shape[0]
    rng = np.random.default_rng(0)
    probas = rng.dirichlet([2, 1, 1], size=n_samples)
    return probas
