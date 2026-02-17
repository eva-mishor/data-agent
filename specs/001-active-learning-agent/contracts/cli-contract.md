# CLI Contract: Active Learning Agent

**Date**: 2026-02-17
**Source**: [spec.md](../spec.md), [research.md](../research.md)

## Entry Point

```
data-agent [OPTIONS] COMMAND [ARGS]
```

## Commands

### `evaluate`

Run a single evaluation pass: analyze model, produce weakness report.

```
data-agent evaluate [OPTIONS]
```

| Option | Type | Required | Default | Description |
|--------|------|----------|---------|-------------|
| `--config` | PATH | Yes | `config.toml` | Path to config file |
| `--output-dir` | PATH | No | From config | Override output directory |
| `--verbose` | FLAG | No | False | Enable DEBUG-level console output |

**Maps to**: US1, FR-001, FR-002, FR-003, FR-011, FR-014

**Output**: Weakness report (JSON) written to output directory. Summary printed to console.

**Exit codes**:
- 0: Success
- 1: Configuration or validation error
- 2: Model interface error (no probability output)
- 3: Dataset error (unreadable, wrong format)

---

### `manifest`

Generate acquisition manifest from a weakness report.

```
data-agent manifest [OPTIONS]
```

| Option | Type | Required | Default | Description |
|--------|------|----------|---------|-------------|
| `--config` | PATH | Yes | `config.toml` | Path to config file |
| `--weakness-report` | PATH | No | Latest in output dir | Path to weakness report |
| `--output-dir` | PATH | No | From config | Override output directory |
| `--review` | FLAG | No | True | Show manifest for approval before writing |
| `--no-review` | FLAG | No | False | Skip review step, write immediately |
| `--verbose` | FLAG | No | False | Enable DEBUG-level console output |

**Maps to**: US2, FR-004, FR-005, FR-006, FR-007, FR-013, FR-015

**Output**: Acquisition manifest (JSON) written to output directory after approval.

**Exit codes**:
- 0: Success (manifest written)
- 1: Configuration or validation error
- 4: Manifest rejected by user
- 5: No weakness report available

---

### `run`

Execute single-pass mode: evaluate + generate manifest in one invocation.

```
data-agent run [OPTIONS]
```

| Option | Type | Required | Default | Description |
|--------|------|----------|---------|-------------|
| `--config` | PATH | Yes | `config.toml` | Path to config file |
| `--output-dir` | PATH | No | From config | Override output directory |
| `--review` | FLAG | No | True | Show manifest for approval |
| `--no-review` | FLAG | No | False | Skip review step |
| `--verbose` | FLAG | No | False | Enable DEBUG-level console output |

**Maps to**: US1+US2 combined, FR-012 (single-pass mode)

---

### `loop`

Execute iterative improvement loop.

```
data-agent loop [OPTIONS]
```

| Option | Type | Required | Default | Description |
|--------|------|----------|---------|-------------|
| `--config` | PATH | Yes | `config.toml` | Path to config file |
| `--output-dir` | PATH | No | From config | Override output directory |
| `--max-iterations` | INT | No | From config | Override max iterations |
| `--threshold` | FLOAT | No | From config | Override performance threshold |
| `--review` | FLAG | No | True | Show manifest for approval each iteration |
| `--no-review` | FLAG | No | False | Skip review step |
| `--verbose` | FLAG | No | False | Enable DEBUG-level console output |

**Maps to**: US3, FR-008, FR-009, FR-012 (loop mode), FR-016, FR-017

**Output**: Per-iteration: weakness report, acquisition manifest, performance report,
composition report. Final: loop summary.

**Exit codes**:
- 0: Loop completed (threshold met or max iterations)
- 1: Configuration or validation error
- 2: Model interface error
- 6: Loop stopped due to error

---

## Config File Schema (TOML)

```toml
[model]
path = "/path/to/model.pkl"          # Path to model or module:callable

[dataset]
path = "/path/to/eval_data.csv"      # CSV or Parquet
format = "csv"                        # "csv" or "parquet"

[catalog]
path = "/path/to/catalog.toml"       # Data catalog file

[inventory]
path = "/path/to/inventory.csv"      # Data inventory file

[output]
dir = "/path/to/output"              # Output directory for all artifacts
log_file = "agent.log"               # Log file name (relative to output dir)

[scoring]
confidence_weight = 0.50
entropy_weight = 0.30
priority_weight = 0.20

[exploration]
tax_rate = 0.10                       # Fraction of manifest entries for exploration

[loop]
max_iterations = 10
performance_threshold = 0.90          # Target accuracy threshold
plateau_window = 3                    # Consecutive iterations to check
plateau_min_improvement = 0.01        # Minimum improvement per iteration

[composition]
skew_threshold = 0.40                 # Flag if any category exceeds this fraction

[evaluation]
min_category_samples = 30             # Minimum samples for reliable category metrics
```
