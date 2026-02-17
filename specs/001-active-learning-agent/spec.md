# Feature Specification: Active Learning Agent

**Feature Branch**: `001-active-learning-agent`
**Created**: 2026-02-01
**Status**: Draft
**Input**: User description: "Build an agent that loops between prediction model performance, identifies the areas of lower confidence and higher entropy and actively insert data to improve model performance to the ingestion pipeline"

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Evaluate Model Weakness Areas (Priority: P1)

A data scientist runs the agent via CLI against their current prediction model to identify areas
where the model performs poorly. The agent reads configuration from a config file specifying model
path, evaluation dataset, and the data catalog (a closed list of data types/verticals ordered by
business priority). It analyzes prediction outputs, calculates confidence scores and entropy across
data categories from the catalog, and produces a ranked report of weakness areas factoring in both
model uncertainty and business priority.

**Why this priority**: Without the ability to identify weakness areas, the agent cannot make any
data improvement decisions. This is the foundational capability that all other stories depend on.

**Independent Test**: Can be tested by providing a trained model, an evaluation dataset, and a data
catalog. The agent produces a weakness report ranking data categories by a composite score of
confidence, entropy, and business priority, delivering immediate diagnostic value.

**Acceptance Scenarios**:

1. **Given** a trained prediction model, an evaluation dataset, and a data catalog, **When** the
   agent analyzes model predictions, **Then** it produces a ranked list of data categories sorted
   by a composite weakness score incorporating confidence, entropy, and business priority
2. **Given** a model with known weak areas (e.g., underrepresented categories), **When** the agent
   evaluates performance, **Then** the identified weakness areas include those known weak categories
3. **Given** a model that performs uniformly well across all categories, **When** the agent evaluates
   performance, **Then** it reports that no significant weakness areas were found and skips
   acquisition recommendations

---

### User Story 2 - Generate Data Acquisition Manifest (Priority: P2)

After identifying weakness areas, the agent generates a prioritized acquisition manifest specifying
which data categories need more data, with quantities and rationale linked to model weaknesses. The
manifest includes a 10% exploration allocation for categories not directly linked to identified
weaknesses. The data scientist can review the manifest before it is written to the pipeline output
directory.

**Why this priority**: This is the core active learning loop - turning identified weaknesses into
actionable data acquisition specifications. Without this, the weakness analysis from US1 is
informational but not actionable.

**Independent Test**: Can be tested by providing a weakness report (output from US1 or mocked),
the data catalog, and the current data inventory. The agent generates an acquisition manifest
targeting weak categories with an exploration allocation, stages it for review, and writes it to
the output directory upon approval.

**Acceptance Scenarios**:

1. **Given** a weakness report identifying low-confidence categories, **When** the agent processes
   the report against the data catalog and current inventory, **Then** it generates an acquisition
   manifest specifying categories to acquire with quantities and rationale
2. **Given** a generated manifest, **When** the data scientist approves it, **Then** the manifest
   is written as a JSON file to the configured pipeline output directory with metadata linking
   each entry to the weakness area it addresses
3. **Given** a weakness report, **When** the agent generates the manifest, **Then** at least 10%
   of the recommended acquisition categories are exploratory (randomly selected from catalog
   categories not flagged as weaknesses)
4. **Given** a weakness area for which the catalog contains no relevant categories, **When** the
   agent generates the manifest, **Then** it reports the gap and flags the weakness as requiring
   catalog expansion

---

### User Story 3 - Run Continuous Improvement Loop (Priority: P3)

The data scientist configures the agent to run a continuous loop: evaluate model performance,
identify weaknesses, generate acquisition manifest, wait for data acquisition and retraining
(triggered externally), and re-evaluate. Each iteration retrains on the full cumulative dataset
(old + new data, re-split). The loop continues until model performance meets defined thresholds
or a maximum iteration count is reached. The agent tracks dataset composition across iterations
and flags distribution skew.

**Why this priority**: This automates the full active learning cycle. It builds on US1 and US2 to
provide iterative improvement, but the manual single-pass workflow (US1 + US2) already delivers
value.

**Independent Test**: Can be tested by running the agent in loop mode with a model, evaluation
set, data catalog, and data inventory. The loop executes multiple iterations, model performance
metrics improve (or plateau) across iterations, and composition reports show dataset evolution.

**Acceptance Scenarios**:

1. **Given** a configured improvement loop with performance thresholds, **When** the agent runs
   multiple iterations, **Then** each iteration produces a performance report showing metrics
   compared to previous iterations and a dataset composition report
2. **Given** a loop running and model performance reaching the target threshold, **When** the
   threshold is met, **Then** the agent stops and reports final performance with a summary of
   all acquisition manifests generated
3. **Given** a loop running and reaching the maximum iteration count without meeting thresholds,
   **When** the limit is reached, **Then** the agent stops, reports current performance, and
   provides diagnostics on why improvement stalled
4. **Given** a loop where a single data category exceeds the configured skew threshold of total
   dataset composition, **When** the agent detects this, **Then** it flags the skew in the
   iteration report as a potential overfitting risk

---

### Edge Cases

- What happens when the model outputs contain no confidence or probability information?
  The agent MUST detect this and report that confidence-based analysis is not possible.
- What happens when the pipeline output directory is unavailable or not writable?
  The agent MUST detect the issue before starting, save the manifest locally as a fallback,
  and alert the user.
- What happens when the evaluation dataset is too small to produce statistically meaningful
  category-level metrics?
  The agent MUST warn when category sample sizes fall below a minimum threshold and flag those
  categories as unreliable.
- What happens when successive iterations show no improvement?
  The agent MUST detect plateaus (e.g., 3 consecutive iterations with <1% improvement) and
  recommend stopping or changing strategy.
- What happens when the data catalog contains fewer than 10 categories?
  The exploration allocation MUST still apply proportionally (at least 1 exploratory category
  when the catalog has 2+ non-weakness categories).
- What happens when all catalog categories are flagged as weaknesses?
  The agent MUST report that no exploration allocation is possible and proceed with weakness-only
  recommendations.
- What happens when the data inventory is empty (cold start)?
  The agent MUST use the business priority ordering from the catalog as the primary ranking
  signal and note that model-based weakness metrics are unavailable or unreliable.

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001**: System MUST accept any prediction model that exposes a probability prediction
  interface (framework-agnostic callable returning per-class probabilities) and an evaluation
  dataset as inputs, and produce per-category confidence and entropy metrics
- **FR-002**: System MUST rank data categories by weakness severity using a composite score of
  low confidence, high entropy, and business priority weight from the data catalog
- **FR-003**: System MUST support configurable segmentation strategies (e.g., by class label,
  by feature range, by data source) for evaluating model performance within categories
- **FR-004**: System MUST identify needed data categories from the data catalog based on
  identified weakness areas and current data inventory
- **FR-005**: System MUST generate a JSON acquisition manifest specifying data categories to
  acquire, with quantities, rationale, and priority ordering, and write it to the configured
  pipeline output directory
- **FR-006**: System MUST tag all manifest entries with metadata: source weakness area, iteration
  number, timestamp, selection rationale, and whether the entry is exploitation or exploration
- **FR-007**: System MUST support a review step where the generated acquisition manifest can be
  inspected and approved before being written to the pipeline output directory
- **FR-008**: System MUST support iterative loop execution with configurable stop conditions
  (performance threshold, max iterations, plateau detection)
- **FR-009**: System MUST produce a performance report after each iteration showing key metrics
  and their change from previous iterations
- **FR-010**: System MUST log all operations with structured logging per constitution
  observability requirements
- **FR-011**: System MUST validate all inputs (model callable interface, dataset file format
  and schema for CSV/Parquet, data catalog format, pipeline output directory) before starting
  analysis
- **FR-012**: System MUST support both single-pass mode (evaluate + generate manifest once) and
  loop mode (continuous improvement)
- **FR-013**: System MUST write output as a JSON acquisition manifest to a configurable directory.
  The manifest MUST follow a defined schema and include metadata describing the contents,
  originating weakness areas, and iteration context
- **FR-014**: System MUST weight weakness rankings by business priority ordering from the data
  catalog, such that higher-priority categories are ranked higher given equivalent model
  uncertainty
- **FR-015**: System MUST allocate at least 10% of acquisition manifest entries to exploration
  categories randomly selected from catalog categories not flagged as weaknesses in the current
  iteration
- **FR-016**: System MUST track dataset composition by category across iterations and include
  a composition report showing distribution changes from the previous iteration
- **FR-017**: System MUST flag when any single category exceeds a configurable skew threshold
  (default: 40% of total dataset) to warn of potential overfitting risk

### Key Entities

- **Evaluation Run**: A single pass of model evaluation against a dataset. Attributes: run ID,
  timestamp, model reference, dataset reference, aggregate metrics, per-category metrics
- **Data Catalog**: The closed list of data types/verticals available for acquisition, ordered
  by business priority. Attributes: catalog ID, list of categories with business priority rank,
  version timestamp
- **Data Category**: A single entry in the data catalog representing a type or vertical of data.
  Attributes: category ID, name, business priority rank, description
- **Data Inventory**: The current holdings of data by category, representing what data already
  exists. Attributes: inventory ID, per-category record counts, last updated timestamp
- **Weakness Report**: An ordered collection of data categories ranked by weakness severity.
  Attributes: report ID, evaluation run reference, ranking criteria (composite of confidence,
  entropy, business priority), category list with scores
- **Acquisition Manifest**: A prioritized specification of data categories to acquire, written
  as a JSON file. Attributes: manifest ID, target weakness areas, per-category quantities and
  rationale, exploration vs. exploitation flag per entry, iteration reference, approval status
- **Improvement Loop**: A configured sequence of evaluation-manifest-retrain cycles. Attributes:
  loop ID, stop conditions, current iteration, performance history, composition history, status
- **Composition Report**: A snapshot of dataset distribution by category for a given iteration.
  Attributes: report ID, iteration reference, per-category counts and percentages, delta from
  previous iteration, skew flags

## Clarifications

### Session 2026-02-15

- Q: How does the data scientist interact with the agent? → A: CLI tool with config files for parameters
- Q: Where does targeted training data come from? → A: Agent recommends categories from a data catalog; actual data acquisition is handled externally
- Q: What prediction model formats must the agent support? → A: Any model exposing a probability prediction interface (framework-agnostic callable)
- Q: What format is the evaluation dataset provided in? → A: Tabular files (CSV, Parquet)
- Q: Concurrency model? → A: Single process (one evaluation/loop at a time)

### Session 2026-02-17 — Design Doc Reconciliation

Reconciled spec with design document (`design_agent.md`) based on user clarifications
(`design_agent_response.md`). Key decisions:

- **Data model reframed**: Agent operates at the data category/type level, not individual records.
  Two inputs: (1) a closed list of data types/verticals (the "data catalog"), ordered by business
  priority; (2) current data inventory (what data already exists by category). Agent output is a
  prioritized acquisition manifest specifying categories to acquire.
- **Actual data acquisition is out of scope**: The agent produces specifications (manifests); a
  separate future process handles fetching data (e.g., internet scraping). The agent does not
  select or move individual records.
- **Business priority ordering**: The data catalog is ordered by business priorities. Weakness
  ranking uses a composite score factoring in business priority weight alongside model uncertainty.
- **10% exploration tax**: At least 10% of manifest entries are exploratory categories not linked
  to identified weaknesses, to prevent over-specialization.
- **Retraining model**: Append new data to old, re-split, retrain on everything (full cumulative
  dataset). The agent does not manage data mixing or training strategy.
- **Dataset composition tracking**: Agent tracks composition by category across iterations and
  flags skew. No replay buffers, no retention recommendations, no rollback. Retraining on the
  full cumulative dataset inherently addresses catastrophic forgetting; the agent monitors only.
- **Manifest output**: Output is a JSON acquisition manifest (not raw data files), following the
  Manifest Pattern from the design doc.
- **Synchronous loop**: Single-process CLI, synchronous iteration.

## Assumptions

- The prediction model exposes a callable interface returning per-class probabilities (e.g.,
  a `predict_proba`-style method); the agent is framework-agnostic
- The evaluation dataset is provided as tabular files (CSV or Parquet), labeled with ground-truth
  values for performance measurement
- A data catalog (closed list of data types/verticals) is provided as input, ordered by business
  priority; the agent recommends from this catalog only
- A data inventory describing current data holdings by category is provided as input
- Actual data acquisition is handled externally; the agent outputs acquisition manifests but does
  not fetch, generate, or move data itself
- Model retraining is handled externally; retraining always uses the full cumulative dataset
  (old + new, re-split, retrain on everything)
- The agent writes JSON manifest files to a configured output directory; downstream processes
  consume these manifests
- The agent runs as a single process; only one evaluation or improvement loop executes at a time

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: The agent identifies weakness areas that correlate with actual model errors -
  at least 80% of flagged categories show below-average model performance on ground truth
- **SC-002**: After one full improvement loop (evaluate-acquire-retrain-evaluate), model
  performance on previously identified weak categories improves by at least 5%
- **SC-003**: The agent completes a single evaluation pass across all categories in the data
  catalog within 10 minutes for a dataset of 100,000 records
- **SC-004**: All acquisition manifest entries are traceable back to the weakness area or
  exploration rationale that motivated their inclusion
- **SC-005**: The continuous loop stops automatically when configured thresholds are met,
  without manual intervention
- **SC-006**: The agent produces structured, human-readable reports that a data scientist can
  use to understand what was done and why, without reading logs
- **SC-007**: Acquisition manifests reflect business priority ordering — higher-priority
  categories appear earlier in the manifest when model uncertainty is equivalent
