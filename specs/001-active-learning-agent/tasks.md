# Tasks: Active Learning Agent

**Input**: Design documents from `/specs/001-active-learning-agent/`
**Prerequisites**: plan.md, spec.md, research.md, data-model.md, contracts/

**Organization**: Tasks are grouped by user story to enable independent implementation and testing of each story.

## Format: `[ID] [P?] [Story] Description`

- **[P]**: Can run in parallel (different files, no dependencies)
- **[Story]**: Which user story this task belongs to (e.g., US1, US2, US3)
- Include exact file paths in descriptions

## Phase 1: Setup (Shared Infrastructure)

**Purpose**: Project initialization, dependencies, and tooling

- [x] T001 Create project structure: `src/`, `src/models/`, `src/services/`, `tests/`, `tests/unit/`, `tests/integration/`, `tests/contract/` directories per plan.md
- [x] T002 Create `pyproject.toml` with project metadata, dependencies (numpy>=1.24, pandas>=2.0, scipy>=1.11, pydantic>=2.0, typer[all]>=0.9, python-json-logger>=2.0, pyarrow>=14.0), dev dependencies (pytest>=7.0, pytest-cov>=4.0), and `[project.scripts]` entry point `data-agent = "src.cli:app"`
- [x] T003 [P] Create `src/__init__.py` and all `__init__.py` files for subpackages (`src/models/__init__.py`, `src/services/__init__.py`)

---

## Phase 2: Foundational (Blocking Prerequisites)

**Purpose**: Core infrastructure that MUST be complete before ANY user story can be implemented

- [x] T004 Implement structured logging setup in `src/logging_config.py`: dual-handler config (JSON file via python-json-logger + simple console), `configure_logging(log_file, verbose)` function per research.md R4 decision. Must satisfy constitution observability requirements (timestamp, operation name, identifiers, outcome in every log entry).
- [x] T005 [P] Implement `ProbabilityPredictor` Protocol in `src/interfaces.py`: `@runtime_checkable` Protocol with `__call__(self, X: np.ndarray) -> np.ndarray` signature per research.md R1 decision. Include shape validation helper that checks output is `(n_samples, n_classes)` with rows summing to ~1.0.
- [x] T006 [P] Implement Pydantic config models in `src/config.py`: `ModelConfig`, `DatasetConfig`, `CatalogConfig`, `InventoryConfig`, `OutputConfig`, `ScoringConfig` (with default weights 0.50/0.30/0.20), `ExplorationConfig` (default tax_rate=0.10), `LoopConfig`, `CompositionConfig` (default skew_threshold=0.40), `EvaluationConfig` (default min_category_samples=30), and root `AgentConfig` model. TOML loading via `tomllib`. Path validation on all file paths. Schema must match `contracts/cli-contract.md` Config File Schema section.
- [x] T007 [P] Implement `DataCatalog` and `DataCategory` Pydantic models in `src/models/catalog.py`: fields per data-model.md. Include `load_catalog(path)` function that reads TOML format (matching quickstart.md catalog example). Validate priority_rank uniqueness and contiguity (1..N).
- [x] T008 [P] Implement `DataInventory` Pydantic model in `src/models/inventory.py`: fields per data-model.md. Include `load_inventory(path, catalog)` function that reads CSV format (matching quickstart.md inventory example). Validate all category_ids exist in provided catalog. Record counts >= 0.
- [x] T009 Implement input validators in `src/validators.py`: `validate_model(model)` checks ProbabilityPredictor protocol conformance with a small test array, `validate_dataset(path, format)` checks file exists and has expected columns, `validate_catalog(path)` loads and validates catalog, `validate_inventory(path, catalog)` loads and validates inventory, `validate_output_dir(path)` checks directory exists and is writable. Per FR-011.

**Checkpoint**: Foundation ready — all shared models, config, logging, and validation in place.

---

## Phase 3: User Story 1 — Evaluate Model Weakness Areas (Priority: P1) — MVP

**Goal**: Run the agent against a prediction model and produce a ranked weakness report by data category, incorporating confidence, entropy, and business priority.

**Independent Test**: Provide a trained model, evaluation dataset, and data catalog. Agent produces a weakness report ranking categories by composite score.

### Implementation for User Story 1

- [x] T010 [P] [US1] Implement `EvaluationRun`, `CategoryMetrics`, and `AggregateMetrics` Pydantic models in `src/models/evaluation.py`: fields per data-model.md. `run_id` auto-generated as UUID. `is_reliable` computed from `sample_count < min_category_samples`.
- [x] T011 [P] [US1] Implement `WeaknessReport` and `WeaknessEntry` Pydantic models in `src/models/weakness.py`: fields per data-model.md. `weakness_score` in [0,1], `is_weakness` computed from threshold. Include `to_json(path)` serialization and `to_console_summary()` for human-readable output (FR-009, SC-006).
- [x] T012 [US1] Implement evaluator service in `src/services/evaluator.py`: `evaluate_model(model, dataset, catalog, config) -> EvaluationRun`. Load dataset via Pandas (CSV/Parquet per config). Group evaluation samples by category (using catalog category_ids). For each category: run model predictions, compute mean confidence (max predicted probability per sample), compute mean entropy (scipy.stats.entropy on prediction vectors), compute accuracy vs ground truth. Flag categories with sample_count < min_category_samples as unreliable. Compute aggregate metrics across all samples. Log record counts, category counts, timing per constitution. Handle edge case: model outputs no probability info → detect and raise with exit code 2. Handle edge case: dataset too small → warn for unreliable categories.
- [x] T013 [US1] Implement ranker service in `src/services/ranker.py`: `rank_weaknesses(evaluation_run, catalog, scoring_config) -> WeaknessReport`. For each category: compute `confidence_signal = 1 - mean_confidence`, compute `entropy_signal = mean_entropy / log(n_classes)`, compute `priority_signal = (n_categories - rank + 1) / n_categories`. Composite score = weighted sum per research.md R2 formula with configurable weights. Sort by descending weakness_score. Mark `is_weakness` based on threshold. Handle edge case: uniform performance → report no significant weaknesses found (US1-AS3). Handle cold start: if all categories unreliable, use business priority as primary signal.
- [x] T014 [US1] Implement `evaluate` CLI command in `src/cli.py`: Create Typer app. `evaluate` command with `--config`, `--output-dir`, `--verbose` options per cli-contract.md. Load config, configure logging, run `validate_*` checks, call `evaluate_model()`, call `rank_weaknesses()`, write weakness report JSON to output dir, print console summary. Exit codes: 0 success, 1 config error, 2 model error, 3 dataset error.
- [x] T015 [US1] Write weakness report JSON to output directory: filename `weakness_report_{run_id}.json`. Include all WeaknessReport fields. Human-readable console summary showing top-N weakness categories with scores and rationale.

**Checkpoint**: `data-agent evaluate --config config.toml` produces a weakness report. US1 is independently functional and testable.

---

## Phase 4: User Story 2 — Generate Data Acquisition Manifest (Priority: P2)

**Goal**: Generate a prioritized JSON acquisition manifest from a weakness report, with 10% exploration allocation, review step, and write to pipeline output directory.

**Independent Test**: Provide a weakness report (from US1 or mocked), data catalog, and data inventory. Agent generates manifest with exploitation + exploration entries, shows for review, writes JSON to output directory.

### Implementation for User Story 2

- [x] T016 [P] [US2] Implement `AcquisitionManifest` and `ManifestEntry` Pydantic models in `src/models/manifest.py`: fields per data-model.md and manifest-schema.json. Include `summary` computed property (total_entries, exploration_count, exploration_pct). Include `to_json(path)` that validates output against `contracts/manifest-schema.json`. Include `to_console_summary()` for review display.
- [x] T017 [US2] Implement manifest builder service in `src/services/manifest_builder.py`: `build_manifest(weakness_report, catalog, inventory, exploration_config, iteration) -> AcquisitionManifest`. Core logic: (1) Select exploitation entries from weakness categories, ordered by weakness_score descending, with quantities based on current inventory gaps. (2) Calculate exploration count = ceil(total_entries * tax_rate), minimum 1 if catalog has 2+ non-weakness categories. (3) Randomly select exploration categories from catalog categories NOT flagged as weaknesses. (4) Tag each entry with entry_type ("exploitation"/"exploration"), rationale, source_weakness_score, priority_rank. (5) Order final manifest by business priority within exploitation entries. Handle edge cases: all categories are weaknesses → no exploration, log warning (spec edge case). Small catalog (<10 categories) → proportional exploration (spec edge case). No relevant categories for weakness → flag gap requiring catalog expansion (US2-AS4).
- [x] T018 [US2] Implement review step in `src/cli.py`: after manifest generation, display manifest summary to console (categories, quantities, exploitation vs exploration breakdown). Prompt user for approval (y/n). If approved: set `approval_status = "approved"`, write to output dir. If rejected: set `approval_status = "rejected"`, exit code 4. Support `--no-review` flag to skip.
- [x] T019 [US2] Implement `manifest` CLI command in `src/cli.py`: `manifest` command with `--config`, `--weakness-report`, `--output-dir`, `--review/--no-review`, `--verbose` per cli-contract.md. Load latest weakness report from output dir if not specified. Load catalog and inventory. Call `build_manifest()`. Run review step. Write `manifest_{manifest_id}.json` to output dir. Exit codes: 0 success, 1 config error, 4 rejected, 5 no weakness report.
- [x] T020 [US2] Implement `run` CLI command in `src/cli.py`: single-pass mode combining evaluate + manifest. Call evaluator → ranker → manifest_builder → review → write. Per FR-012.

**Checkpoint**: `data-agent run --config config.toml` evaluates model and produces a reviewed acquisition manifest. US1 + US2 both independently functional.

---

## Phase 5: User Story 3 — Run Continuous Improvement Loop (Priority: P3)

**Goal**: Iterative loop that evaluates, generates manifests, tracks composition, and stops on configured conditions (threshold met, max iterations, plateau).

**Independent Test**: Run agent in loop mode. Multiple iterations execute, performance reports show iteration-over-iteration metrics, composition reports show dataset evolution, loop stops on configured condition.

### Implementation for User Story 3

- [x] T021 [P] [US3] Implement `ImprovementLoop` Pydantic model in `src/models/loop.py`: fields per data-model.md. Status enum with state transitions. `performance_history` and `manifest_history` tracking. Include `is_plateau(window, min_improvement)` method and `should_stop()` method checking all stop conditions.
- [x] T022 [P] [US3] Implement `CompositionReport` and `CompositionEntry` Pydantic models in `src/models/composition.py`: fields per data-model.md. Include `to_json(path)` and `to_console_summary()`. Computed fields: `percentage`, `delta_count`, `delta_pct` (from previous iteration), `skew_flags`.
- [x] T023 [US3] Implement composition tracker service in `src/services/composition_tracker.py`: `track_composition(inventory, catalog, previous_report, skew_threshold, iteration) -> CompositionReport`. Compute per-category percentages from inventory. If previous_report provided: compute deltas. Flag categories exceeding skew_threshold (default 40%). Per FR-016, FR-017.
- [x] T024 [US3] Implement loop controller service in `src/services/loop_controller.py`: `run_loop(config) -> ImprovementLoop`. Orchestrates: (1) Initialize loop state. (2) Each iteration: reload inventory from file (may have been updated externally after data acquisition), call evaluator, call ranker, call manifest_builder, run review step (if enabled), write manifest, call composition_tracker, write performance report, write composition report. (3) Check stop conditions: performance_threshold met → stopped_threshold, max_iterations reached → stopped_max_iter, plateau detected (N consecutive iterations with < min_improvement) → stopped_plateau. (4) Between iterations: wait for external data acquisition + retraining (prompt user to continue or provide updated model/dataset paths). (5) Write loop summary on completion. Log each iteration: iteration number, performance delta, composition changes. Handle edge case: no improvement plateau → recommend stopping (spec edge case).
- [x] T025 [US3] Implement performance report generation in `src/services/loop_controller.py` or `src/services/evaluator.py`: `generate_performance_report(current_run, previous_runs) -> dict`. Show key metrics (accuracy, confidence, entropy) and delta from previous iteration. Write as `performance_report_{iteration}.json`. Per FR-009.
- [x] T026 [US3] Implement `loop` CLI command in `src/cli.py`: `loop` command with `--config`, `--output-dir`, `--max-iterations`, `--threshold`, `--review/--no-review`, `--verbose` per cli-contract.md. Call `run_loop()`. Print final summary with all iterations, manifests generated, performance trajectory, stop reason. Exit codes: 0 completed, 1 config error, 2 model error, 6 stopped on error.

**Checkpoint**: `data-agent loop --config config.toml` runs iterative improvement. All three user stories independently functional.

---

## Phase 6: Polish & Cross-Cutting Concerns

**Purpose**: Edge case hardening, output quality, and validation

- [x] T027 [P] Handle edge case: pipeline output directory unavailable — in `src/validators.py` and `src/services/manifest_builder.py`, save manifest locally as fallback and alert user (spec edge case)
- [x] T028 [P] Handle edge case: data inventory empty (cold start) — in `src/services/ranker.py`, use business priority as primary signal when model metrics are unreliable, add note to weakness report (spec edge case)
- [x] T029 [P] Validate manifest output against JSON Schema — in `src/models/manifest.py`, validate `to_json()` output against `specs/001-active-learning-agent/contracts/manifest-schema.json` before writing
- [x] T030 Run quickstart.md validation: create sample config, catalog, and inventory files matching quickstart.md examples, run `data-agent evaluate` and `data-agent run` against them, verify output matches expected formats

---

## Dependencies & Execution Order

### Phase Dependencies

- **Phase 1 (Setup)**: No dependencies — start immediately
- **Phase 2 (Foundational)**: Depends on Phase 1 completion — BLOCKS all user stories
- **Phase 3 (US1)**: Depends on Phase 2 completion
- **Phase 4 (US2)**: Depends on Phase 2 completion; integrates with US1 output (weakness reports) but can be tested with mocked weakness reports
- **Phase 5 (US3)**: Depends on Phase 2 completion; orchestrates US1 + US2 components; can be tested with mocked evaluator/manifest builder
- **Phase 6 (Polish)**: Depends on Phases 3-5 completion

### User Story Dependencies

- **US1 (P1)**: Standalone after Phase 2 — no cross-story dependencies
- **US2 (P2)**: Consumes US1 output (WeaknessReport), but can be tested independently with mocked reports
- **US3 (P3)**: Orchestrates US1 + US2 in a loop; depends on both being implemented for full integration

### Within Each User Story

- Models (Pydantic) before services (business logic)
- Services before CLI commands
- CLI commands integrate models + services

### Parallel Opportunities

**Phase 2** (after Phase 1):
```
T004 (logging) ──┐
T005 (protocol) ─┤── all in parallel
T006 (config)  ──┤
T007 (catalog) ──┤
T008 (inventory)─┘
T009 (validators) ── after T005-T008 (uses their models)
```

**Phase 3** (US1):
```
T010 (evaluation models) ──┐── parallel
T011 (weakness models)   ──┘
T012 (evaluator service)  ── after T010
T013 (ranker service)     ── after T011, T012
T014 (evaluate CLI)       ── after T012, T013
T015 (report output)      ── after T014
```

**Phase 4** (US2):
```
T016 (manifest models) ── can start immediately (parallel with US1 if desired)
T017 (manifest builder) ── after T016
T018 (review step)      ── after T017
T019 (manifest CLI)     ── after T017, T018
T020 (run CLI)          ── after T014 (US1), T019 (US2)
```

**Phase 5** (US3):
```
T021 (loop model)         ──┐── parallel
T022 (composition model)  ──┘
T023 (composition tracker) ── after T022
T024 (loop controller)     ── after T021, T023, T020 (US2)
T025 (performance report)  ── after T024
T026 (loop CLI)            ── after T024
```

---

## Implementation Strategy

### MVP First (User Story 1 Only)

1. Complete Phase 1: Setup (T001-T003)
2. Complete Phase 2: Foundational (T004-T009)
3. Complete Phase 3: US1 (T010-T015)
4. **STOP and VALIDATE**: Run `data-agent evaluate --config config.toml` with sample data
5. Verify weakness report output, console summary, structured logs

### Incremental Delivery

1. Setup + Foundational → Foundation ready
2. Add US1 → `data-agent evaluate` works → MVP
3. Add US2 → `data-agent run` works → evaluate + manifest in one pass
4. Add US3 → `data-agent loop` works → full iterative improvement
5. Polish → edge case hardening, schema validation

---

## Notes

- [P] tasks = different files, no dependencies
- [Story] label maps task to specific user story for traceability
- Each user story is independently completable and testable
- Commit after each task or logical group
- Stop at any checkpoint to validate story independently
