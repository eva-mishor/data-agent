# Research: Active Learning Agent

**Date**: 2026-02-17
**Feature**: 001-active-learning-agent

## R1: Model Interface Pattern

**Decision**: Use `typing.Protocol` with a `__call__` signature accepting `np.ndarray` and
returning `np.ndarray` of shape `(n_samples, n_classes)`.

**Rationale**: Protocol uses structural subtyping — sklearn, PyTorch, TensorFlow, and custom
models all work without inheritance. Simpler than ABC (no registration), more explicit than
raw `Callable` (self-documents the contract). `@runtime_checkable` enables optional `isinstance`
validation at the trust boundary.

**Alternatives considered**:
- Raw `Callable[[np.ndarray], np.ndarray]`: Works but doesn't document domain contract
- ABC with explicit inheritance: Forces framework users to subclass; breaks decoupling
- No type hint: Loses static checking and makes contract implicit

**Interface**:
```python
@runtime_checkable
class ProbabilityPredictor(Protocol):
    def __call__(self, X: np.ndarray) -> np.ndarray: ...
    # Input: (n_samples, n_features) → Output: (n_samples, n_classes), rows sum to 1.0
```

## R2: Composite Weakness Score

**Decision**: Weighted linear combination of three normalized signals with configurable weights.

**Formula**:
```
weakness_score = w_conf * (1 - confidence) + w_ent * (entropy / max_entropy) + w_prior * priority_weight
```

Where:
- `confidence` ∈ [0, 1] (mean model confidence for the category)
- `entropy` normalized to [0, 1] by dividing by `log(n_classes)`
- `priority_weight` = `(n_categories - rank + 1) / n_categories` (inverse rank normalization)

**Default weights**: `confidence=0.50, entropy=0.30, priority=0.20`

**Rationale**: Linear combination is interpretable and tunable by data scientists. Confidence
and entropy are correlated, so confidence gets higher weight. Business priority acts as a
tiebreaker (20%), not the dominant signal. Weights are configurable in the config file.

**Alternatives considered**:
- Equal weights (0.33 each): Double-counts model uncertainty since confidence and entropy correlate
- Rank-based (ordinal ranking of each signal, then combine): Loses magnitude information
- Multiplicative: Harder to interpret and tune

## R3: CLI and Configuration

**Decision**: Typer (CLI) + TOML (config format) + Pydantic (validation)

**CLI — Typer**:
Type-hint-driven CLI built on Click. Less boilerplate than Click's decorator stacking, vastly
less than argparse. Built-in shell completion and Rich integration.

**Config — TOML**:
Explicit typing (no silent coercion like YAML's `NO` → `false`). Designed for application
config. Human-editable. Python 3.11+ has `tomllib` in stdlib; no external dependency needed.

**Validation — Pydantic v2**:
Runtime validation at the trust boundary (config file parsing). Clear error messages. Validates
paths, types, ranges on instantiation. One dependency that eliminates a class of runtime errors.

**Interaction pattern**: Config file is source of truth. CLI args override specific values.
Pydantic model is the single validated object passed throughout the application.

**Alternatives considered**:
- Click: More verbose; Typer wraps it with less boilerplate
- argparse: Too verbose for the number of options needed
- YAML: Silent type coercion is a footgun for data tools
- JSON: Harder for humans to edit, no comments
- dataclasses: No runtime validation
- raw dicts: Typo-prone, no validation

## R4: Structured Logging

**Decision**: stdlib `logging` + `python-json-logger`

**Rationale**: Minimal dependency (~100 LOC library). Uses Python's standard logging API — zero
learning curve. Dual output (JSON to file, human-readable to console) is a two-handler
configuration in ~15 lines. No processor chains or unfamiliar abstractions.

**Setup**: `logging.config.dictConfig` with two handlers:
- `file` handler: `JsonFormatter`, writes JSON Lines to log file, DEBUG level
- `console` handler: Simple text formatter, INFO level (or DEBUG with `--verbose`)

**Structured data**: Via stdlib's `extra={}` dict on log calls. python-json-logger serializes
these as top-level JSON fields.

**Alternatives considered**:
- structlog: Processor chains and bound loggers are overkill for a single-process CLI tool.
  Adds unfamiliar API and ~50+ LOC of config.
- stdlib alone with custom JSON Formatter: DIY effort not worth it when python-json-logger exists
- No structured logging: Constitution requires JSON-format structured logging

## R5: Data Format Decisions

**Decision**: Use existing formats from the ecosystem; no custom formats.

| Artifact | Format | Rationale |
|----------|--------|-----------|
| Data catalog | TOML or CSV | TOML for small catalogs (config-like); CSV for larger ones |
| Data inventory | CSV or JSON | Per-category record counts; simple tabular or key-value |
| Acquisition manifest (output) | JSON | Spec requirement; structured, schema-validated |
| Evaluation dataset | CSV/Parquet | Spec requirement; Pandas reads both natively |
| Config file | TOML | Consistent with R3 decision |
| Performance reports | JSON | Structured, parseable, can render to console |
| Composition reports | JSON | Structured, includes deltas and skew flags |
| Logs | JSON Lines | Constitution requirement; one JSON object per line |

## Dependency Summary

| Package | Version | Purpose |
|---------|---------|---------|
| numpy | >=1.24 | Array operations, metrics computation |
| pandas | >=2.0 | Tabular data I/O (CSV, Parquet) |
| scipy | >=1.11 | Entropy calculation (scipy.stats) |
| pydantic | >=2.0 | Config and schema validation |
| typer[all] | >=0.9 | CLI framework (includes Click, Rich) |
| python-json-logger | >=2.0 | Structured JSON logging |
| pyarrow | >=14.0 | Parquet file support for Pandas |
| pytest | >=7.0 | Testing (dev dependency) |
| pytest-cov | >=4.0 | Coverage reporting (dev dependency) |
