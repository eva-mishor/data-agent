# Quickstart: Active Learning Agent

## Prerequisites

- Python 3.11+
- A trained prediction model that exposes `predict_proba(X) → ndarray(n_samples, n_classes)`
- An evaluation dataset (CSV or Parquet) with ground-truth labels
- A data catalog file listing available data categories
- A data inventory file listing current data holdings by category

## Install

```bash
pip install -e ".[dev]"
```

## Setup

### 1. Create a config file (`config.toml`)

```toml
[model]
path = "my_model:predict_proba"     # module:callable or path to pickle

[dataset]
path = "data/eval_dataset.csv"
format = "csv"

[catalog]
path = "data/catalog.toml"

[inventory]
path = "data/inventory.csv"

[output]
dir = "output/"
```

### 2. Create a data catalog (`data/catalog.toml`)

```toml
[[categories]]
category_id = "financial"
name = "Financial Services"
priority_rank = 1
description = "Banking and financial transaction data"

[[categories]]
category_id = "healthcare"
name = "Healthcare"
priority_rank = 2
description = "Medical and health records data"

[[categories]]
category_id = "retail"
name = "Retail"
priority_rank = 3
description = "E-commerce and retail transaction data"
```

### 3. Create a data inventory (`data/inventory.csv`)

```csv
category_id,record_count
financial,5000
healthcare,3000
retail,8000
```

## Usage

### Single evaluation (identify weaknesses)

```bash
data-agent evaluate --config config.toml
```

Outputs a weakness report to `output/`.

### Generate acquisition manifest

```bash
data-agent run --config config.toml
```

Evaluates the model, generates and reviews an acquisition manifest, writes it to `output/`.

### Run improvement loop

```bash
data-agent loop --config config.toml --max-iterations 5
```

Iterates: evaluate → manifest → (external: acquire + retrain) → re-evaluate.

## Output

All artifacts are written to the configured output directory:

```
output/
├── weakness_report_<run_id>.json
├── manifest_<manifest_id>.json
├── performance_report_<iteration>.json
├── composition_report_<iteration>.json
└── agent.log
```
