"""Input validation functions (FR-011)."""

from __future__ import annotations

import logging
from pathlib import Path

import numpy as np

from src.interfaces import ProbabilityPredictor, validate_prediction_output
from src.models.catalog import DataCatalog, load_catalog
from src.models.inventory import DataInventory, load_inventory

logger = logging.getLogger(__name__)


def validate_model(model: object) -> None:
    """Validate that a model conforms to the ProbabilityPredictor protocol.

    Performs a structural check and a small test prediction to verify output shape.

    Raises:
        TypeError: If the model is not callable or doesn't match the protocol.
        ValueError: If the test prediction output is malformed.
    """
    if not isinstance(model, ProbabilityPredictor):
        raise TypeError(
            f"Model must satisfy ProbabilityPredictor protocol (__call__(X) -> ndarray). "
            f"Got {type(model).__name__}"
        )

    # Run a small test prediction to verify output shape
    test_input = np.zeros((2, 1), dtype=np.float64)
    try:
        output = model(test_input)
    except Exception as exc:
        raise ValueError(
            f"Model test prediction failed on (2, 1) input: {exc}"
        ) from exc

    if not isinstance(output, np.ndarray):
        raise TypeError(
            f"Model must return np.ndarray, got {type(output).__name__}"
        )
    validate_prediction_output(output, n_samples=2)


def validate_dataset(path: Path, fmt: str) -> None:
    """Validate that a dataset file exists and has expected structure.

    Raises:
        FileNotFoundError: If the dataset file does not exist.
        ValueError: If the format is unsupported or the file is unreadable.
    """
    if not path.is_file():
        raise FileNotFoundError(f"Dataset file not found: {path}")

    if fmt == "csv":
        import pandas as pd

        try:
            df = pd.read_csv(path, nrows=0)
        except Exception as exc:
            raise ValueError(f"Cannot read CSV dataset {path}: {exc}") from exc
        if df.columns.empty:
            raise ValueError(f"Dataset {path} has no columns")
    elif fmt == "parquet":
        import pandas as pd

        try:
            df = pd.read_parquet(path, engine="pyarrow")
        except Exception as exc:
            raise ValueError(f"Cannot read Parquet dataset {path}: {exc}") from exc
        if df.columns.empty:
            raise ValueError(f"Dataset {path} has no columns")
    else:
        raise ValueError(f"Unsupported dataset format: {fmt!r} (expected 'csv' or 'parquet')")


def validate_catalog(path: Path) -> DataCatalog:
    """Load and validate a data catalog.

    Raises:
        FileNotFoundError: If the catalog file does not exist.
        pydantic.ValidationError: If the catalog is invalid.
    """
    if not path.is_file():
        raise FileNotFoundError(f"Catalog file not found: {path}")
    return load_catalog(path)


def validate_inventory(path: Path, catalog: DataCatalog) -> DataInventory:
    """Load and validate a data inventory against a catalog.

    Raises:
        FileNotFoundError: If the inventory file does not exist.
        ValueError: If the inventory contains invalid data.
    """
    if not path.is_file():
        raise FileNotFoundError(f"Inventory file not found: {path}")
    return load_inventory(path, catalog)


def validate_output_dir(path: Path) -> None:
    """Validate that the output directory exists and is writable.

    Creates the directory if it doesn't exist.

    Raises:
        OSError: If the directory cannot be created or is not writable.
    """
    path.mkdir(parents=True, exist_ok=True)
    if not path.is_dir():
        raise OSError(f"Output path is not a directory: {path}")

    # Test writability
    test_file = path / ".write_test"
    try:
        test_file.touch()
        test_file.unlink()
    except OSError as exc:
        raise OSError(f"Output directory is not writable: {path}: {exc}") from exc
