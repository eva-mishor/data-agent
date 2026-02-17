# Implementation Plan: Active Learning Agent

**Branch**: `001-active-learning-agent` | **Date**: 2026-02-17 | **Spec**: [spec.md](spec.md)
**Input**: Feature specification from `/specs/001-active-learning-agent/spec.md`

## Summary

Build a CLI-based active learning agent that evaluates a prediction model's performance by
category, identifies weakness areas using a composite score of confidence, entropy, and business
priority, and generates JSON acquisition manifests specifying which data categories to acquire.
The agent supports single-pass and iterative loop modes, includes a 10% exploration tax, and
tracks dataset composition drift across iterations.

## Technical Context

**Language/Version**: Python 3.11+ (per constitution: "Python-based training data analysis tool")
**Primary Dependencies**: NumPy/SciPy (metrics), Pandas (tabular I/O), Pydantic v2 (validation), Typer (CLI), python-json-logger (logging)
**Storage**: File-based (JSON manifests, CSV/Parquet datasets, TOML config files)
**Testing**: pytest + pytest-cov
**Target Platform**: Linux/macOS CLI (single-process)
**Project Type**: Single project
**Performance Goals**: Single evaluation pass on 100K records within 10 minutes (SC-003)
**Constraints**: Single-process synchronous execution; no external services required at runtime
**Scale/Scope**: Single-user CLI tool; data catalogs expected to have tens to low hundreds of categories; datasets up to ~100K records

## Constitution Check

*GATE: Must pass before Phase 0 research. Re-check after Phase 1 design.*

### I. Simplicity — PASS

| Principle | Status | Notes |
|-----------|--------|-------|
| YAGNI — simplest solution first | PASS | Single-process CLI, file-based I/O, no database, no API server |
| No speculative generalization | PASS | Agent outputs manifests only; data acquisition and retraining are explicitly out of scope |
| Single responsibility per component | PASS | Clear separation: evaluator, ranker, manifest generator, loop controller, composition tracker |
| No premature abstraction | PASS | No plugin systems, no generic frameworks; direct implementation of spec requirements |

### II. Observability — PASS

| Principle | Status | Notes |
|-----------|--------|-------|
| Structured logging (JSON) | PASS | FR-010 requires structured logging; python-json-logger planned |
| Log entries with timestamp, operation, identifiers, outcome | PASS | Will be enforced in logging module |
| Error context (operation, input state, error type, stack trace) | PASS | stdlib logging with exc_info=True |
| Data transformation logging (counts in/out, duration, anomalies) | PASS | Evaluation runs will log record counts, category counts, timing |
| Metrics exposure | PASS | Performance reports (FR-009) and composition reports (FR-016) serve as metrics |

### Security — PASS

| Principle | Status | Notes |
|-----------|--------|-------|
| No sensitive data in logs | PASS | Agent processes model outputs and category metadata; no credentials in data path |
| External data source validation | PASS | FR-011 requires input validation before processing |
| File path sanitization | PASS | Config-specified paths will be validated and sanitized |
| Pinned dependencies | PASS | Will use pinned versions in pyproject.toml |
| Input schema validation | PASS | FR-011; Pydantic models for config, catalog, inventory |

**Gate Result: PASS** — No violations. No complexity justifications needed.

## Project Structure

### Documentation (this feature)

```text
specs/001-active-learning-agent/
├── spec.md                          # Feature specification
├── plan.md                          # This file
├── research.md                      # Phase 0: technology decisions
├── data-model.md                    # Phase 1: entity definitions
├── quickstart.md                    # Phase 1: getting started guide
├── contracts/
│   ├── cli-contract.md              # Phase 1: CLI interface contract
│   └── manifest-schema.json         # Phase 1: JSON Schema for acquisition manifest
├── checklists/
│   └── requirements.md              # Spec quality checklist
└── tasks.md                         # Phase 2 output (/speckit.tasks)
```

### Source Code (repository root)

```text
src/
├── __init__.py
├── cli.py                  # Typer CLI entry point (evaluate, manifest, run, loop)
├── config.py               # Pydantic config models, TOML loading
├── models/
│   ├── __init__.py
│   ├── catalog.py          # DataCatalog, DataCategory models
│   ├── inventory.py        # DataInventory model
│   ├── evaluation.py       # EvaluationRun, CategoryMetrics, AggregateMetrics
│   ├── weakness.py         # WeaknessReport, WeaknessEntry
│   ├── manifest.py         # AcquisitionManifest, ManifestEntry
│   ├── composition.py      # CompositionReport, CompositionEntry
│   └── loop.py             # ImprovementLoop state
├── services/
│   ├── __init__.py
│   ├── evaluator.py        # Model evaluation, confidence/entropy computation
│   ├── ranker.py           # Composite weakness scoring, ranking
│   ├── manifest_builder.py # Manifest generation with exploration tax
│   ├── composition_tracker.py  # Dataset composition tracking and skew detection
│   └── loop_controller.py  # Iterative loop orchestration
├── interfaces.py           # ProbabilityPredictor protocol
├── logging_config.py       # Structured logging setup
└── validators.py           # Input validation (FR-011)

tests/
├── conftest.py             # Shared fixtures (model stubs, sample data)
├── unit/
│   ├── test_evaluator.py
│   ├── test_ranker.py
│   ├── test_manifest_builder.py
│   ├── test_composition_tracker.py
│   └── test_validators.py
├── integration/
│   ├── test_single_pass.py     # evaluate + manifest end-to-end
│   └── test_loop.py            # Multi-iteration loop
└── contract/
    └── test_manifest_schema.py # Validate output against JSON Schema

pyproject.toml              # Project metadata, dependencies, tool config
```

**Structure Decision**: Single project layout. This is a single-process CLI tool with no
separate frontend/backend or API components. All code lives under `src/`, all tests under
`tests/`. Models are Pydantic data classes (not ORM); services contain business logic.

## Complexity Tracking

No constitution violations. No complexity justifications needed.

## Re-check: Constitution Compliance Post-Design

### I. Simplicity — PASS

- **YAGNI**: No unnecessary abstractions. Each service module maps to one spec capability.
  No plugin system, no generic framework, no ORM. File-based I/O throughout.
- **Single responsibility**: evaluator (FR-001), ranker (FR-002/FR-014), manifest_builder
  (FR-004/FR-005/FR-015), composition_tracker (FR-016/FR-017), loop_controller (FR-008).
  Each module does one thing.
- **No premature abstraction**: Direct implementation. The `ProbabilityPredictor` Protocol is
  the only abstraction, and it's required by the spec (framework-agnostic model interface).

### II. Observability — PASS

- python-json-logger provides JSON-structured logging to file with zero custom formatters.
- Console gets human-readable output via simple formatter.
- All services will log: operation name, input identifiers, record counts, durations.
- Performance and composition reports are structured JSON artifacts.

### Security — PASS

- Pydantic validates all external inputs (config, catalog, inventory, dataset schema).
- File paths validated and sanitized in `validators.py`.
- Dependencies pinned in `pyproject.toml`.
- No credentials in the data path; no external API calls.

**Post-Design Gate Result: PASS**
