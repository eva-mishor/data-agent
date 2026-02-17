"""Protocol definitions and validation helpers for model interfaces."""

from __future__ import annotations

from typing import Protocol, runtime_checkable

import numpy as np


@runtime_checkable
class ProbabilityPredictor(Protocol):
    """Callable that returns class-probability predictions for input samples."""

    def __call__(self, X: np.ndarray) -> np.ndarray: ...


def validate_prediction_output(output: np.ndarray, n_samples: int) -> None:
    """Validate that prediction output conforms to probability distribution rules.

    Args:
        output: Model output to validate.
        n_samples: Expected number of rows (samples).

    Raises:
        ValueError: If the output shape or probability constraints are violated.
    """
    if output.ndim != 2:
        raise ValueError(
            f"Prediction output must be 2D, got {output.ndim}D with shape {output.shape}"
        )

    if output.shape[0] != n_samples:
        raise ValueError(
            f"Expected {n_samples} samples, got {output.shape[0]} "
            f"(shape {output.shape})"
        )

    row_sums = output.sum(axis=1)
    bad_rows = np.where(np.abs(row_sums - 1.0) > 1e-5)[0]
    if bad_rows.size > 0:
        worst_idx = bad_rows[0]
        raise ValueError(
            f"Rows must sum to ~1.0 (tolerance 1e-5). "
            f"Row {worst_idx} sums to {row_sums[worst_idx]:.8f} "
            f"({bad_rows.size} bad row(s) total)"
        )
