# Data Model: Active Learning Agent

**Date**: 2026-02-17
**Feature**: 001-active-learning-agent
**Source**: [spec.md](spec.md) Key Entities + [research.md](research.md)

## Entities

### DataCatalog

The closed list of data types/verticals available for acquisition, ordered by business priority.

| Field | Type | Constraints | Description |
|-------|------|-------------|-------------|
| catalog_id | str | Required, unique | Identifier for this catalog version |
| categories | list[DataCategory] | Required, non-empty | Ordered list of categories |
| version_timestamp | datetime | Required | When this catalog was created/updated |

**Source format**: TOML or CSV file provided as input.

### DataCategory

A single entry in the data catalog.

| Field | Type | Constraints | Description |
|-------|------|-------------|-------------|
| category_id | str | Required, unique within catalog | Stable identifier |
| name | str | Required | Human-readable name |
| priority_rank | int | Required, >= 1 | Business priority (1 = highest) |
| description | str | Optional | What this category covers |

**Validation**: `priority_rank` values must be unique and contiguous (1..N).

### DataInventory

Current data holdings by category.

| Field | Type | Constraints | Description |
|-------|------|-------------|-------------|
| inventory_id | str | Required | Identifier for this inventory snapshot |
| entries | dict[str, int] | Required | Map of category_id → record count |
| last_updated | datetime | Required | When inventory was last refreshed |

**Validation**: All category_ids must exist in the associated DataCatalog. Record counts >= 0.

### EvaluationRun

A single pass of model evaluation.

| Field | Type | Constraints | Description |
|-------|------|-------------|-------------|
| run_id | str | Auto-generated (UUID) | Unique run identifier |
| timestamp | datetime | Auto-generated | When evaluation started |
| model_reference | str | Required | Path or identifier of the model evaluated |
| dataset_reference | str | Required | Path to evaluation dataset |
| aggregate_metrics | AggregateMetrics | Computed | Overall model performance |
| category_metrics | list[CategoryMetrics] | Computed | Per-category breakdown |

### CategoryMetrics

Per-category evaluation results.

| Field | Type | Constraints | Description |
|-------|------|-------------|-------------|
| category_id | str | Required | References DataCategory |
| sample_count | int | >= 0 | Number of evaluation samples in this category |
| mean_confidence | float | [0, 1] | Average prediction confidence |
| mean_entropy | float | >= 0 | Average prediction entropy |
| accuracy | float | [0, 1] | Fraction of correct predictions |
| is_reliable | bool | Computed | False if sample_count < minimum threshold |

### AggregateMetrics

Overall model performance summary.

| Field | Type | Constraints | Description |
|-------|------|-------------|-------------|
| total_samples | int | >= 0 | Total evaluation samples |
| overall_accuracy | float | [0, 1] | Overall model accuracy |
| mean_confidence | float | [0, 1] | Mean confidence across all samples |
| mean_entropy | float | >= 0 | Mean entropy across all samples |

### WeaknessReport

Ranked list of categories by weakness severity.

| Field | Type | Constraints | Description |
|-------|------|-------------|-------------|
| report_id | str | Auto-generated (UUID) | Unique report identifier |
| evaluation_run_id | str | Required | References EvaluationRun |
| ranking_weights | dict[str, float] | Required | Weights used (confidence, entropy, priority) |
| entries | list[WeaknessEntry] | Computed | Categories ranked by weakness score |

### WeaknessEntry

A single entry in the weakness report.

| Field | Type | Constraints | Description |
|-------|------|-------------|-------------|
| category_id | str | Required | References DataCategory |
| weakness_score | float | [0, 1] | Composite score (higher = more critical) |
| confidence_signal | float | [0, 1] | Normalized confidence component |
| entropy_signal | float | [0, 1] | Normalized entropy component |
| priority_signal | float | [0, 1] | Normalized priority component |
| is_weakness | bool | Computed | True if weakness_score exceeds threshold |

### AcquisitionManifest

The JSON output file specifying data to acquire.

| Field | Type | Constraints | Description |
|-------|------|-------------|-------------|
| manifest_id | str | Auto-generated (UUID) | Unique manifest identifier |
| iteration | int | >= 1 | Loop iteration number (1 for single-pass) |
| timestamp | datetime | Auto-generated | When manifest was generated |
| evaluation_run_id | str | Required | References source EvaluationRun |
| entries | list[ManifestEntry] | Required, non-empty | Categories to acquire |
| approval_status | str | "pending" \| "approved" \| "rejected" | Review status |
| total_entries | int | Computed | Count of entries |
| exploration_count | int | Computed | Count of exploration entries |
| exploration_pct | float | Computed | exploration_count / total_entries |

### ManifestEntry

A single entry in the acquisition manifest.

| Field | Type | Constraints | Description |
|-------|------|-------------|-------------|
| category_id | str | Required | References DataCategory |
| category_name | str | Required | Human-readable name |
| quantity | int | > 0 | Recommended number of records to acquire |
| entry_type | str | "exploitation" \| "exploration" | Whether driven by weakness or exploration |
| rationale | str | Required | Why this category was selected |
| source_weakness_score | float \| null | [0, 1] or null | Weakness score (null for exploration) |
| priority_rank | int | >= 1 | Business priority rank from catalog |

### CompositionReport

Dataset composition snapshot for an iteration.

| Field | Type | Constraints | Description |
|-------|------|-------------|-------------|
| report_id | str | Auto-generated (UUID) | Unique report identifier |
| iteration | int | >= 1 | Loop iteration number |
| timestamp | datetime | Auto-generated | When report was generated |
| total_records | int | >= 0 | Total records across all categories |
| entries | list[CompositionEntry] | Required | Per-category breakdown |
| skew_flags | list[str] | Computed | category_ids exceeding skew threshold |
| skew_threshold | float | (0, 1) | Configured threshold (default 0.40) |

### CompositionEntry

Per-category composition data.

| Field | Type | Constraints | Description |
|-------|------|-------------|-------------|
| category_id | str | Required | References DataCategory |
| record_count | int | >= 0 | Current count for this category |
| percentage | float | [0, 1] | Fraction of total dataset |
| delta_count | int | Any | Change from previous iteration |
| delta_pct | float | Any | Change in percentage from previous iteration |

### ImprovementLoop

State of an iterative improvement run.

| Field | Type | Constraints | Description |
|-------|------|-------------|-------------|
| loop_id | str | Auto-generated (UUID) | Unique loop identifier |
| status | str | "running" \| "stopped_threshold" \| "stopped_max_iter" \| "stopped_plateau" \| "stopped_error" | Current state |
| current_iteration | int | >= 0 | Current iteration count |
| max_iterations | int | > 0 | Configured maximum |
| performance_threshold | float | [0, 1] | Target metric threshold |
| plateau_window | int | > 0 | Consecutive iterations to check for plateau |
| plateau_min_improvement | float | > 0 | Minimum improvement to avoid plateau flag |
| performance_history | list[AggregateMetrics] | Computed | Metrics per iteration |
| manifest_history | list[str] | Computed | manifest_ids generated per iteration |

## Relationships

```
DataCatalog 1──* DataCategory
DataInventory *──1 DataCategory (via category_id key)
EvaluationRun 1──* CategoryMetrics
EvaluationRun 1──1 AggregateMetrics
WeaknessReport *──1 EvaluationRun
WeaknessReport 1──* WeaknessEntry
WeaknessEntry *──1 DataCategory
AcquisitionManifest *──1 EvaluationRun
AcquisitionManifest 1──* ManifestEntry
ManifestEntry *──1 DataCategory
CompositionReport 1──* CompositionEntry
CompositionEntry *──1 DataCategory
ImprovementLoop 1──* EvaluationRun (via iterations)
ImprovementLoop 1──* AcquisitionManifest (via manifest_history)
ImprovementLoop 1──* CompositionReport (via iterations)
```

## State Transitions

### AcquisitionManifest.approval_status
```
pending → approved (user approves via review step)
pending → rejected (user rejects via review step)
```

### ImprovementLoop.status
```
running → stopped_threshold (performance target met)
running → stopped_max_iter (max iterations reached)
running → stopped_plateau (no improvement detected)
running → stopped_error (unrecoverable error)
```
