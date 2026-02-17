# data-agent

Active learning agent for training data analysis. Loops between model evaluation, weakness identification, and data acquisition to iteratively improve model performance.

## What it does

1. **Evaluate** — Runs a prediction model against an evaluation dataset, computing per-category confidence scores and entropy
2. **Rank weaknesses** — Produces a ranked weakness report using a composite score of confidence, entropy, and business priority from a data catalog
3. **Generate manifest** — Creates a prioritized data acquisition manifest targeting weak categories, with a configurable exploration allocation (default 10%) for discovery
4. **Loop** — Repeats evaluate → manifest cycles until a performance threshold is met or a plateau is detected

## Installation

```bash
pip install -e ".[dev]"
```

Requires Python 3.11+.

## Usage

All commands read from a TOML config file (default: `config.toml`).

```bash
# Single evaluation pass — produces a weakness report
data-agent evaluate --config config.toml

# Generate acquisition manifest from the latest weakness report
data-agent manifest --config config.toml

# Single pass: evaluate + manifest in one invocation
data-agent run --config config.toml

# Iterative improvement loop
data-agent loop --config config.toml --max-iterations 10 --threshold 0.95
```

Common flags:

| Flag | Description |
|---|---|
| `--config` | Path to TOML config file (default: `config.toml`) |
| `--output-dir` | Override output directory from config |
| `--verbose` | Enable DEBUG-level console output |
| `--review / --no-review` | Show manifest for human approval (default: on) |

## Configuration

The TOML config file defines:

```toml
[model]
path = "mypackage.model:classifier"  # module:callable or path to .pkl

[dataset]
path = "data/eval.csv"
format = "csv"  # csv or parquet

[catalog]
path = "data/catalog.json"

[inventory]
path = "data/inventory.json"

[output]
dir = "output"

[scoring]
confidence_weight = 0.50
entropy_weight = 0.30
priority_weight = 0.20

[exploration]
tax_rate = 0.10

[loop]
max_iterations = 10
performance_threshold = 0.90
plateau_window = 3
plateau_min_improvement = 0.01
```

## Project structure

```
src/
├── cli.py              # Typer CLI entry point
├── config.py           # Pydantic config models (TOML loader)
├── interfaces.py       # Abstract base classes
├── validators.py       # Input validation
├── models/
│   ├── catalog.py      # Data catalog model
│   ├── inventory.py    # Current data inventory
│   ├── evaluation.py   # Evaluation run results
│   ├── weakness.py     # Weakness report
│   ├── manifest.py     # Acquisition manifest
│   ├── composition.py  # Dataset composition tracking
│   └── loop.py         # Loop state model
└── services/
    ├── evaluator.py           # Model evaluation
    ├── ranker.py              # Weakness ranking
    ├── manifest_builder.py    # Manifest generation
    ├── composition_tracker.py # Composition analysis
    └── loop_controller.py     # Iterative loop orchestration
tests/
```

## Development

```bash
# Run tests
pytest

# Lint
ruff check .
```
