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
Future: Conventional augmentation
        ↓
Future: Generative augmentation
        ↓
Final comparative evaluation

p00 — Data Preparation
p00-data-preparation.ipynb
This notebook prepares the RF measurement data used by the subsequent
Graph-XGB pipeline.
It includes the original Graph-XGB preprocessing workflow and uses the
local packages:
rf_calibrator
tems_trp_parser
Repository path handling was adjusted for the standalone research
repository.
p01 — Graph/Data Pipeline
p01-data-pipeline.ipynb
This notebook performs the main Graph-XGB data pipeline, including:
loading processed RF measurements,
calibration,
feature preparation,
train/validation/test partition handling,
graph construction,
node feature scaling,
RF target scaling.
The resulting graph is saved as:
results/baseline/final-clean-graph.pt
p02 — Graph-XGB Baseline Reproduction
p02-training-v8.ipynb
This notebook reproduces the Graph-XGB v8 baseline training pipeline.
The current configuration retains the original model settings, including:
GNN hidden dimension: 32
Attention heads:      4
Dropout:              0.3
Learning rate:        0.001
Weight decay:         0.01
Maximum epochs:       3000
Early-stop patience:  300
PCA dimensions:       10
Target-specific XGBoost regressors are trained for:
RSSI
RSRP
RSRQ
SNR
CQI
The baseline artefacts are stored under:
results/baseline/
including the processed graph and trained model artefacts required by the
evaluation notebook.
p02-v8-pystyle-load-with-visual.ipynb loads the generated baseline
artefacts for evaluation and visualisation.
p03 — Limited-Data Experiment
p03-limited-data-experiment.ipynb
This notebook extends the baseline Graph-XGB experiment to limited
measurement conditions.
The amount of labelled indoor training data is progressively reduced
while retaining the same validation and test sets.
Results are stored under:
results/limited_data/
The consolidated result table is saved as:
results/limited_data/limited_data_results.csv
Environment
The project uses:
Python 3.12
mise
uv
The environment is managed through:
mise.toml
pyproject.toml
uv.lock
The local Graph-XGB support packages are included under:
packages/
├── rf-calibrator/
└── tems-trp-parser/
and are installed as editable local dependencies through uv.
Setup
1. Clone the repository
git clone <repository-url>
cd graph-xgb-limited-data-augmentation
2. Install mise tools
mise install
3. Synchronise the Python environment
For the CPU configuration:
mise exec -- uv sync --extra cpu
4. Verify the environment
mise exec -- uv run python --version
Example development environment:
Python 3.12.7
Core package imports can be checked using:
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
Jupyter Kernel
Install the project environment as a Jupyter kernel:
mise exec -- uv run python -m ipykernel install \
  --user \
  --name graph-xgb-limited-data \
  --display-name "Python (Graph-XGB Limited Data)"
Select the following kernel when running the notebooks:
Python (Graph-XGB Limited Data)
The interpreter should resolve to the repository environment:
<repository>/.venv/bin/python3
Running the Experiments
Run the notebooks in the following order:
1. src/p00-data-preparation.ipynb
2. src/p01-data-pipeline.ipynb
3. src/p02-training-v8.ipynb
4. src/p02-v8-pystyle-load-with-visual.ipynb
5. src/p03-limited-data-experiment.ipynb
The order is important because later notebooks depend on artefacts
generated by earlier stages.
In particular:
p01
  → final-clean-graph.pt

p02-training-v8
  → trained Graph-XGB baseline artefacts

p02 evaluation
  → baseline evaluation

p03
  → limited-data results
Reproducibility
The experiments use a fixed random seed:
42
The baseline and limited-data experiments use the same underlying graph,
validation partition, and test partition.
Only the available labelled training measurements are modified for the
limited-data experiments.
The environment is locked using uv.lock to support reproducible
dependency installation.
Results
Baseline artefacts:
results/baseline/
Limited-data experiment outputs:
results/limited_data/
The limited-data results are intended to quantify how Graph-XGB
performance changes as the available labelled indoor training data
decreases.
These results will subsequently be compared against augmentation-based
training strategies.
Planned Next Steps
The next stages of the research will investigate:
conventional augmentation or resampling strategies;
conditional Variational Autoencoder (cVAE)-based augmentation;
synthetic indoor RF sample generation;
Graph-XGB retraining using augmented training data;
comparison against the limited-data baseline;
analysis of RSSI and CQI performance under measurement scarcity.
The central objective is to determine whether synthetic training samples
can recover predictive performance lost when real indoor measurements
are limited.
Source and Attribution
The baseline preprocessing, graph construction, and Graph-XGB modelling
workflow are based on the original Graph-XGB research implementation.
This repository adapts the original workflow for a standalone research
environment and extends it with limited-data and subsequent augmentation
experiments.
Original framework:
Graph-XGB: A Hybrid GNN Framework for Outdoor-to-Indoor 5G Signal
Reconstruction via Aerial-Only UAV RF Sensing
The original implementation and associated research remain the work of
their respective authors.
Research Context
This repository is maintained as part of a research project investigating:
Generative AI-Enhanced Spatial-Temporal Inference for 3D Indoor 5G
Coverage Mapping
The current repository focuses on baseline reproduction, measurement
scarcity analysis, and data augmentation experiments for indoor 5G
signal reconstruction.

## Week 4 Results Summary

Floor-balanced conventional augmentation was evaluated using Gaussian jitter and spatial IDW across 100%, 50%, 25%, and 10% supervision levels. IDW produced small improvements in CQI prediction at 100% and 50% supervision, while both augmentation methods degraded performance at 25% and 10% supervision. This indicates that conventional augmentation can be beneficial when sufficient real measurements remain available, but becomes less reliable in extremely limited-data settings. The degradation at lower supervision levels suggests that synthetic expansion alone cannot compensate for insufficient real spatial measurements. These results provide the baseline motivation for evaluating conditional generative augmentation in Week 5.

## Floor-Balanced Augmentation Strategy

Rather than applying a fixed augmentation factor, each indoor floor was augmented towards a target of 200 training samples. For each floor, the required number of synthetic samples was calculated as the difference between 200 and the number of available real training measurements. Two conventional augmentation methods were evaluated: Gaussian jitter and floor-aware spatial IDW. Only training measurements were used to generate synthetic samples, while validation and test measurements remained unchanged.

A limitation of the floor-balanced approach is that some low-data scenarios contain too few real measurements on individual floors to support reliable same-floor spatial interpolation, particularly for IDW.

### Week 5 — Conditional Generative Augmentation

Two cVAE augmentation strategies were implemented and evaluated:

- Variant A: cVAE in raw RF feature space
- Variant B: cVAE in 10-dimensional PCA representation space derived from Graph-XGB embeddings

Both variants were evaluated under 100%, 50%, 25%, and 10% indoor supervision settings.

Synthetic data quality was assessed using reconstruction error, synthetic-to-real standard deviation ratios, floor-level sample balance, exact duplicate rate, and numerical validity checks.

Variant B showed better distributional fidelity than Variant A at the 50% and 25% supervision levels. At 10% supervision, both variants exhibited severe variance collapse, indicating that the available training data may be insufficient for reliable cVAE generation under extreme data scarcity.

No final conclusion regarding CQI prediction performance is made at this stage. Downstream Graph-XGB evaluation will be conducted in Week 6.