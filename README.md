# Graph-XGB Limited-Data Augmentation

This repository contains the experimental implementation for investigating
Graph-XGB performance under limited indoor 5G measurement conditions.

The project extends the original Graph-XGB framework for 3D
outdoor-to-indoor (O2I) signal reconstruction by progressively reducing
the amount of labelled indoor training data. The resulting limited-data
baseline will subsequently be used to evaluate conventional and
generative data augmentation methods.

---

## Research Objective

Indoor 5G signal reconstruction depends on labelled indoor measurements,
which are expensive and time-consuming to collect.

This project investigates the following research question:

> How does Graph-XGB performance change when labelled indoor training
> measurements are limited, and can data augmentation mitigate the
> resulting performance degradation?

The research focuses particularly on RSSI and CQI prediction while
retaining all five RF targets used by the Graph-XGB baseline:

- RSSI
- RSRP
- RSRQ
- SNR
- CQI

---

## Baseline: Graph-XGB

Graph-XGB is a hybrid framework for outdoor-to-indoor 5G signal
reconstruction.

The baseline pipeline combines:

1. RF data preprocessing and calibration
2. 3D graph construction
3. Graph Attention Network-based feature encoding
4. PCA-based embedding compression
5. Target-specific XGBoost regression

The reproduced baseline dataset contains:

| Component | Count |
|---|---:|
| Total nodes | 613 |
| External nodes | 229 |
| Internal nodes | 384 |
| Directed graph edges | 9,668 |
| Internal training nodes | 268 |
| Internal validation nodes | 58 |
| Internal test nodes | 58 |

The original Graph-XGB preprocessing and baseline notebooks were retained
with repository-path adjustments required for this standalone research
repository.

The underlying preprocessing, graph construction, and baseline modelling
logic were not intentionally modified.

---

## Limited-Data Experiments

To investigate measurement scarcity, only the labelled indoor training
set is reduced.

The validation and test partitions remain unchanged across experiments
to support consistent comparison.

| Scenario | Training data | Training nodes |
|---|---:|---:|
| Full | 100% | 268 |
| Limited-75 | 75% | 201 |
| Limited-50 | 50% | 134 |
| Limited-25 | 25% | 67 |

A fixed random seed is used to support reproducibility.

```text
SEED = 42
```

The initial limited-data experiments establish the performance degradation
caused by progressively reducing labelled indoor measurements.
These results will provide the baseline for subsequent augmentation
experiments.

## Repository Structure
```text
graph-xgb-limited-data-augmentation/
├── packages/
│   ├── rf-calibrator/
│   └── tems-trp-parser/
├── src/
│   ├── data/
│   │   ├── kml/
│   │   ├── processed/
│   │   └── tems/
│   ├── models/
│   └── evaluation/
├── p00-data-preparation.ipynb
├── p01-data-pipeline.ipynb
├── p01-data-pipeline-with-visual.ipynb
├── p02-training-v8.ipynb
├── p02-v8-pystyle-load-with-visual.ipynb
├── p03-limited-data-experiment.ipynb
├── configs/
│   └── limited_data.yaml
├── docs/
│   └── experimental_design.md
├── results/
│   ├── baseline/
│   └── limited_data/
├── mise.toml
├── pyproject.toml
├── uv.lock
├── .gitignore
└── README.md
```

## Experimental Workflow

The current research workflow is:

```text
p00: Data preparation
  ↓
p01: Data pipeline and graph construction
  ↓
p02: Graph-XGB v8 baseline training
  ↓
p02: Baseline loading, evaluation and visualisation
  ↓
p03: Limited-data experiments
  ↓
p04: Conventional augmentation
  ↓
p05: Generative augmentation
  ↓
p06: Downstream Graph-XGB evaluation
  ↓
Final comparative evaluation
```

---

## Notebook Overview

### p00 — Data Preparation

**Notebook:** `src/p00-data-preparation.ipynb`

Prepares the RF measurement data used by the subsequent Graph-XGB pipeline.

Main tasks:

- original Graph-XGB preprocessing workflow
- RF measurement preparation
- use of the local `rf_calibrator` and `tems_trp_parser` packages
- repository path adaptation for the standalone research repository

---

### p01 — Graph/Data Pipeline

**Notebook:** `src/p01-data-pipeline.ipynb`

Builds the Graph-XGB data pipeline.

Main tasks:

- load processed RF measurements
- calibration and feature preparation
- train/validation/test partition handling
- graph construction
- node feature scaling
- RF target scaling

Generated graph:

```text
results/baseline/final-clean-graph.pt
```

---

### p02 — Graph-XGB Baseline Reproduction

**Notebook:** `src/p02-training-v8.ipynb`

Reproduces the Graph-XGB v8 baseline training pipeline.

Current model configuration:

| Parameter | Value |
|---|---:|
| GNN hidden dimension | 32 |
| Attention heads | 4 |
| Dropout | 0.3 |
| Learning rate | 0.001 |
| Weight decay | 0.01 |
| Maximum epochs | 3000 |
| Early-stop patience | 300 |
| PCA dimensions | 10 |

Target-specific XGBoost regressors are trained for:

- RSSI
- RSRP
- RSRQ
- SNR
- CQI

Baseline artefacts are stored under:

```text
results/baseline/
```

The evaluation notebook:

```text
src/p02-v8-pystyle-load-with-visual.ipynb
```

loads these artefacts for evaluation and visualisation.

---

### p03 — Limited-Data Experiments

**Notebook:** `src/p03-limited-data-experiment.ipynb`

Extends the baseline Graph-XGB experiment to limited indoor measurement conditions.

The amount of labelled indoor training data is progressively reduced while keeping the validation and test partitions fixed.

Limited-data scenarios:

- 100%
- 50%
- 25%
- 10%

Results are stored under:

```text
results/limited_data/
```

Consolidated results:

```text
results/limited_data/limited_data_results.csv
```

---

### p05 — Conditional VAE Augmentation

**Notebook:** `src/p05_cvae_augmentation.ipynb`

Implements and evaluates conditional VAE-based augmentation under limited indoor supervision.

Two variants are evaluated:

- **Variant A:** cVAE trained in the raw RF feature space
- **Variant B:** cVAE trained in the 10-component Graph-XGB representation space

Both variants are evaluated under:

- 100% supervision
- 50% supervision
- 25% supervision
- 10% supervision

Synthetic data quality is assessed using:

- reconstruction error
- synthetic-to-real distribution statistics
- standard-deviation ratio
- range checks
- exact duplicate detection
- NaN/Inf checks
- floor-level sample balance

---

## Environment

The project uses:

- Python 3.12
- `mise`
- `uv`

The environment is managed through:

```text
mise.toml
pyproject.toml
uv.lock
```

Local Graph-XGB support packages are included under:

```text
packages/
├── rf-calibrator/
└── tems-trp-parser/
```

These packages are installed as editable local dependencies through `uv`.

---

## Setup

### 1. Clone the repository

```bash
git clone <repository-url>
cd graph-xgb-limited-data-augmentation
```

### 2. Install mise tools

```bash
mise install
```

### 3. Synchronise the Python environment

For the CPU configuration:

```bash
mise exec -- uv sync --extra cpu
```

### 4. Verify the environment

```bash
mise exec -- uv run python --version
```

Example development environment:

```text
Python 3.12.7
```

Core package imports can be checked using:

```bash
mise exec -- uv run python - <<'PY'
import numpy
import pandas
import sklearn
import torch
import torch_geometric
import xgboost
import rf_calibrator
import tems_trp_parser

print("Environment OK")
PY
```

---

## Jupyter Kernel

Install the project environment as a Jupyter kernel:

```bash
mise exec -- uv run python -m ipykernel install \
  --user \
  --name graph-xgb-limited-data \
  --display-name "Python (Graph-XGB Limited Data)"
```

Select:

```text
Python (Graph-XGB Limited Data)
```

The interpreter should resolve to:

```text
./.venv/bin/python3
```

---

## Running the Experiments

Run the notebooks in the following order:

1. `src/p00-data-preparation.ipynb`
2. `src/p01-data-pipeline.ipynb`
3. `src/p02-training-v8.ipynb`
4. `src/p02-v8-pystyle-load-with-visual.ipynb`
5. `src/p03-limited-data-experiment.ipynb`
6. `src/p05_cvae_augmentation.ipynb`
7. `src/p06_downstream_augmentation_experiment.ipynb`

The order is important because later stages depend on artefacts generated by earlier notebooks.

```text
p01
  ↓
final-clean-graph.pt

p02-training-v8
  ↓
trained Graph-XGB baseline artefacts

p02 evaluation
  ↓
baseline evaluation

p03
  ↓
limited-data results

p05
  ↓
cVAE augmentation results
```

---

## Reproducibility

The experiments use a fixed random seed:

```text
42
```

The baseline and limited-data experiments use the same:

- underlying graph
- validation partition
- test partition

Only the available labelled indoor training measurements are modified for the limited-data experiments.

The dependency environment is locked using:

```text
uv.lock
```

---

## Results

Baseline artefacts:

```text
results/baseline/
```

Limited-data experiment outputs:

```text
results/limited_data/
```

The limited-data experiments quantify how Graph-XGB performance changes as the amount of labelled indoor training data decreases.

The generative augmentation experiments evaluate whether synthetic samples can improve training under measurement scarcity.

---

## Current Research Focus

The current research investigates whether conditional generative augmentation can improve Graph-XGB prediction when only limited indoor RF measurements are available for training supervision.

The primary downstream evaluation focuses on:

- CQI RMSE
- CQI MAE
- CQI R²

Synthetic-data quality is also analysed to understand when the augmentation model remains reliable and when variance collapse occurs.

---

## Next Steps

The next stage will:

- integrate synthetic samples into the Graph-XGB training pipeline
- retrain Graph-XGB using real + synthetic data
- compare augmentation strategies under 100%, 50%, 25% and 10% supervision
- run repeated experiments using multiple random seeds
- report mean and standard deviation
- compare downstream CQI RMSE, MAE and R²

---

## Source and Attribution

The baseline preprocessing, graph construction, and Graph-XGB modelling workflow are based on the original Graph-XGB research implementation.

**Original framework:**

> Graph-XGB: A Hybrid GNN Framework for Outdoor-to-Indoor 5G Signal Reconstruction via Aerial-Only UAV RF Sensing

This repository adapts the original workflow for a standalone research environment and extends it with limited-data and augmentation experiments.

The original implementation and associated research remain the work of their respective authors.

---

## Research Context

This repository is maintained as part of the research project:

> **Generative AI-Enhanced Spatial-Temporal Inference for 3D Indoor 5G Coverage Mapping**

The current work focuses on:

- Graph-XGB baseline reproduction
- measurement-scarcity analysis
- limited-data experiments
- generative data augmentation
- downstream CQI prediction under limited indoor supervision

## Week 4 Results Summary

Floor-balanced conventional augmentation was evaluated using Gaussian jitter and spatial IDW across 100%, 50%, 25%, and 10% supervision levels. IDW produced small improvements in CQI prediction at 100% and 50% supervision, while both augmentation methods degraded performance at 25% and 10% supervision. This indicates that conventional augmentation can be beneficial when sufficient real measurements remain available, but becomes less reliable in extremely limited-data settings. The degradation at lower supervision levels suggests that synthetic expansion alone cannot compensate for insufficient real spatial measurements. These results provide the baseline motivation for evaluating conditional generative augmentation in Week 5.

## Floor-Balanced Augmentation Strategy

Rather than applying a fixed augmentation factor, each indoor floor was augmented towards a target of 200 training samples. For each floor, the required number of synthetic samples was calculated as the difference between 200 and the number of available real training measurements. Two conventional augmentation methods were evaluated: Gaussian jitter and floor-aware spatial IDW. Only training measurements were used to generate synthetic samples, while validation and test measurements remained unchanged.

A limitation of the floor-balanced approach is that some low-data scenarios contain too few real measurements on individual floors to support reliable same-floor spatial interpolation, particularly for IDW.

### Week 5 - Conditional Generative Augmentation

Two cVAE augmentation strategies were implemented and evaluated:

- Variant A: cVAE in raw RF feature space
- Variant B: cVAE in 10-dimensional PCA representation space derived from Graph-XGB embeddings

Both variants were evaluated under 100%, 50%, 25%, and 10% indoor supervision settings.

Synthetic data quality was assessed using reconstruction error, synthetic-to-real standard deviation ratios, floor-level sample balance, exact duplicate rate, and numerical validity checks.

Variant B showed better distributional fidelity than Variant A at the 50% and 25% supervision levels. At 10% supervision, both variants exhibited severe variance collapse, indicating that the available training data may be insufficient for reliable cVAE generation under extreme data scarcity.

No final conclusion regarding CQI prediction performance is made at this stage. Downstream Graph-XGB evaluation will be conducted in Week 6.

### p06 - Downstream Augmentation Experiments

**Notebook:** `src/p06_downstream_augmentation_experiment.ipynb`

Evaluates the downstream effect of cVAE-based augmentation in the Graph-XGB pipeline.

Three approaches are compared:

- Baseline: real training data only
- Variant A: Raw RF cVAE augmentation
- Variant B: 10-PC cVAE augmentation

Experiments are conducted under:

- 100% supervision
- 50% supervision
- 25% supervision
- 10% supervision

The downstream XGBoost models are evaluated using three random seeds:

```text
42, 52, 62
```

The GNN/PCA representation is kept fixed at seed 42 to preserve compatibility with the Week 5 synthetic PC representation.
The main evaluation metrics are:
- CQI RMSE
- CQI MAE
- CQI R²
Week 6 results show that both cVAE variants improve CQI RMSE at 25% supervision, while both variants perform worse than the baseline under the 10% supervision setting.