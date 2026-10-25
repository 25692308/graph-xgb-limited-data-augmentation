# Graph-XGB Limited-Data Augmentation

This repository contains the experimental implementation for investigating whether conditional generative data augmentation can improve Graph-XGB prediction under limited indoor 5G measurement conditions.

The project extends the original Graph-XGB framework for 3D outdoor-to-indoor (O2I) signal reconstruction by progressively reducing the amount of labelled indoor training data and evaluating conventional and conditional generative augmentation strategies.

---

## Research Question

Indoor 5G signal reconstruction depends on labelled indoor measurements, which can be expensive and time-consuming to collect.

This project investigates the following research question:

> **Can conditional generative data augmentation improve CQI prediction performance in Graph-XGB when only limited indoor RF measurements are available for training supervision?**

CQI is the primary downstream target. The complete Graph-XGB evaluation retains all five RF targets:

- RSSI
- RSRP
- RSRQ
- SNR
- CQI

The main downstream evaluation metrics are:

- RMSE
- MAE
- R²

---

## Baseline: Graph-XGB

Graph-XGB is a hybrid framework for outdoor-to-indoor 5G signal reconstruction.

The baseline pipeline combines:

1. RF data preprocessing and calibration
2. 3D graph construction
3. Graph Attention Network-based feature encoding
4. PCA-based embedding compression
5. Target-specific XGBoost regression

The reproduced dataset contains:

| Component | Count |
|---|---:|
| Total nodes | 613 |
| External nodes | 229 |
| Internal nodes | 384 |
| Internal training nodes | 268 |
| Internal validation nodes | 58 |
| Internal test nodes | 58 |

The original Graph-XGB preprocessing, graph construction, and baseline modelling workflow were retained with repository-path and environment adaptations required for this standalone research repository.

---

## Experimental Design

### Limited-Data Scenarios

Only the labelled indoor training measurements are progressively reduced.

The validation and test partitions remain fixed to support consistent comparison.

| Scenario | Training fraction | Real training nodes |
|---|---:|---:|
| Full | 100% | 268 |
| Limited-50 | 50% | 134 |
| Limited-25 | 25% | 67 |
| Limited-10 | 10% | 27 |

The limited-data selection uses a fixed split seed of 42.

---

## Augmentation Strategies

Three augmentation approaches are evaluated.

### Conventional Augmentation

Two floor-aware conventional methods are used:

- Gaussian jitter
- spatial inverse distance weighting (IDW)

Synthetic samples are generated using training measurements only. Validation and test measurements are never used for augmentation.

The floor-balanced strategy augments each indoor floor towards a target of 200 training samples where feasible.

### Variant A — Raw RF cVAE

A conditional variational autoencoder is trained directly in the raw RF feature space.

Synthetic RF measurements are generated conditionally using the available limited-data training measurements.

### Variant B — 10-PC cVAE

A second conditional variational autoencoder operates in the 10-dimensional PCA representation derived from the Graph-XGB embeddings.

This variant investigates whether augmentation in the learned Graph-XGB representation space is more effective than augmentation directly in the RF feature space.

---

## Experimental Pipeline

```text
p00: Data preparation
  ↓
p01: Data pipeline and graph construction
  ↓
p02: Graph-XGB baseline reproduction
  ↓
p03: Limited-data experiments
  ↓
p04: Conventional augmentation
  ↓
p05: Conditional generative augmentation
     ├── Variant A: Raw RF cVAE
     └── Variant B: 10-PC cVAE
  ↓
p06: Downstream Graph-XGB evaluation
  ↓
p07: Final comparison, ablation and failure analysis
```

---

## Notebook Overview

### p00 — Data Preparation

**Notebook:** `src/p00-data-preparation.ipynb`

Prepares the RF measurement data used by the Graph-XGB pipeline.

Main tasks include:

- original Graph-XGB preprocessing workflow
- RF measurement preparation
- use of the local `rf_calibrator` and `tems_trp_parser` packages
- repository-path adaptation

---

### p01 — Graph/Data Pipeline

**Notebook:** `src/p01-data-pipeline.ipynb`

Builds the Graph-XGB graph and data pipeline.

Main tasks include:

- loading processed RF measurements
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

### p02 — Graph-XGB Baseline

**Notebook:** `src/p02-training-v8.ipynb`

Reproduces the Graph-XGB v8 baseline training pipeline.

Core configuration:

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

Target-specific XGBoost regressors are trained for RSSI, RSRP, RSRQ, SNR, and CQI.

Baseline artefacts are stored under:

```text
results/baseline/
```

---

### p03 — Limited-Data Experiments

**Notebook:** `src/p03_limited_data_experiment.ipynb`

Evaluates Graph-XGB under:

- 100% supervision
- 50% supervision
- 25% supervision
- 10% supervision

The validation and test partitions remain fixed while only the available labelled indoor training measurements are reduced.

Results are stored under:

```text
results/limited_data/
```

---

### p04 — Conventional Augmentation

**Notebook:** `src/p04_conventional_augmentation.ipynb`

Evaluates floor-aware conventional augmentation using:

- Gaussian jitter
- spatial IDW

The experiments investigate whether conventional synthetic expansion can compensate for reduced indoor training supervision.

Results are stored under:

```text
results/augmentation/
```

---

### p05 — Conditional VAE Augmentation

**Notebook:** `src/p05_cvae_augmentation.ipynb`

Implements and evaluates two conditional generative augmentation approaches:

- **Variant A:** Raw RF cVAE
- **Variant B:** 10-PC cVAE

Both variants are evaluated under 100%, 50%, 25%, and 10% supervision.

Synthetic-data quality is assessed using:

- reconstruction error
- synthetic-to-real distribution statistics
- standard-deviation ratio
- range checks
- exact duplicate detection
- NaN/Inf checks
- floor-level sample balance

At 10% supervision, both cVAE variants show substantial loss of synthetic variance, indicating difficulty learning reliable conditional distributions from extremely limited real measurements.

Results are stored under:

```text
results/cvae/
```

---

### p06 — Downstream Augmentation Evaluation

**Notebook:** `src/p06_downstream_augmentation_experiment.ipynb`

Evaluates the downstream effect of cVAE augmentation in the Graph-XGB pipeline.

Three approaches are compared:

- Baseline — real training measurements only
- Variant A — Raw RF cVAE augmentation
- Variant B — 10-PC cVAE augmentation

The downstream XGBoost experiments use three random seeds:

```text
42, 52, 62
```

The GNN/PCA representation and limited-measurement selection remain fixed to maintain compatibility with the generated representation and experimental design.

Synthetic samples are introduced at the downstream decoder stage rather than inserted as new graph nodes.

Results are stored under:

```text
results/downstream_evaluation/
```

---

### p07 — Final Analysis

**Notebook:** `src/p07_final_analysis.ipynb`

Integrates the experimental results and performs:

- baseline degradation analysis
- conventional vs generative augmentation comparison
- CQI RMSE/MAE/R² analysis
- exploratory paired statistical tests
- Raw RF vs 10-PC representation ablation
- synthetic quality vs downstream performance analysis
- all-target failure analysis
- final research-question evaluation

Results and figures are stored under:

```text
results/final_results/
```

---

## Key Results

### CQI RMSE

| Real training data | Baseline | Floor Jitter | Floor IDW | Raw RF cVAE | 10-PC cVAE | Best |
|---|---:|---:|---:|---:|---:|---|
| 100% | 3.0161 | 3.0172 | 2.9914 | **2.9432** | 3.1364 | Raw RF cVAE |
| 50% | 3.0046 | 3.1017 | 3.0086 | 3.0284 | **2.9706** | 10-PC cVAE |
| 25% | 3.2926 | 3.5477 | 3.5477 | **3.2091** | 3.2562 | Raw RF cVAE |
| 10% | **3.3097** | 3.3708 | 3.3656 | 3.3339 | 3.3639 | Baseline |

The clearest limited-data improvement occurs at **25% supervision**.

Compared with the matched baseline:

- Raw RF cVAE improves CQI RMSE by approximately **2.50%**
- 10-PC cVAE improves CQI RMSE by approximately **1.07%**

Both variants also improve CQI MAE and R² at this supervision level.

At **10% supervision**, neither conventional nor cVAE augmentation improves CQI RMSE over the baseline.

---

## Raw RF vs Latent-Space Augmentation

Neither representation is universally superior.

| Supervision | Preferred cVAE variant |
|---|---|
| 100% | Raw RF |
| 50% | 10-PC |
| 25% | Raw RF |
| 10% | Raw RF, although neither improves the baseline |

This indicates that the effectiveness of the augmentation representation depends on the amount of available real supervision.

---

## Synthetic Data Quality

No exact duplicate, NaN, or infinite synthetic samples were detected in the final cVAE experiments.

However, synthetic variance preservation deteriorated substantially under the 10% supervision condition.

Approximate mean synthetic-to-real standard-deviation ratios at 10% supervision were:

- Raw RF cVAE: **0.065**
- 10-PC cVAE: **0.073**

This variance collapse occurs alongside downstream performance degradation.

The current experiments establish an association between these observations but do not establish that variance collapse alone causes the downstream degradation.

---

## Main Finding

The results support a conditional rather than universal benefit from generative augmentation.

> **Conditional generative augmentation can improve CQI prediction under moderate measurement scarcity, but its effectiveness depends on the amount of real supervision and the representation used for synthetic generation. Under extreme data scarcity, augmentation may provide no benefit or degrade downstream performance.**

The 25% supervision condition provides the clearest evidence that cVAE augmentation can improve Graph-XGB CQI prediction under limited indoor measurement availability.

The 10% condition demonstrates an important limitation: when too little real supervision remains, the generative models exhibit substantial variance collapse and the additional synthetic samples do not improve downstream CQI prediction.

---

## Limitations

Several limitations should be considered when interpreting the results.

### Fixed limited-data selection

The limited-measurement subsets use a fixed selection seed.

Therefore, the current results do not quantify variability caused by observing different subsets of indoor measurements.

### Exploratory statistical testing

The downstream cVAE evaluation uses three XGBoost seeds while the measurement-selection split remains fixed.

Consequently, the paired statistical tests in the final analysis are treated as **exploratory** rather than strong evidence of general statistical significance across independently sampled measurement subsets.

### Conventional augmentation comparison

The conventional augmentation experiments were conducted using a single-run protocol, whereas the downstream cVAE experiments report results across three XGBoost seeds.

The integrated comparison with conventional methods should therefore be interpreted descriptively.

### Fixed augmentation target

The augmentation pipeline targets up to 200 samples per floor.

Under severe data scarcity, this can produce a large synthetic-to-real ratio.

The present experiments do not isolate augmentation amount as a causal factor. A controlled augmentation-ratio or target-per-floor ablation is therefore left for future work.

### Single-building evaluation

The current experiments use measurements from a single building.

Cross-building evaluation would be required to determine whether the findings generalise to different indoor geometries, materials, and RF environments.

---

## Repository Structure

```text
graph-xgb-limited-data-augmentation/
├── packages/
│   ├── rf-calibrator/
│   └── tems-trp-parser/
├── src/
│   ├── data/
│   ├── evaluation/
│   ├── p00-data-preparation.ipynb
│   ├── p01-data-pipeline.ipynb
│   ├── p01-data-pipeline-with-visual.ipynb
│   ├── p02-training-v8.ipynb
│   ├── p02-v8-pystyle-load-with-visual.ipynb
│   ├── p03_limited_data_experiment.ipynb
│   ├── p04_conventional_augmentation.ipynb
│   ├── p05_cvae_augmentation.ipynb
│   ├── p06_downstream_augmentation_experiment.ipynb
│   └── p07_final_analysis.ipynb
├── configs/
│   └── limited_data.yaml
├── docs/
│   └── experimental_design.md
├── results/
│   ├── baseline/
│   ├── limited_data/
│   ├── augmentation/
│   ├── cvae/
│   ├── downstream_evaluation/
│   └── final_results/
├── mise.toml
├── pyproject.toml
├── uv.lock
├── .gitignore
└── README.md
```

---

## Environment

The project uses:

- Python 3.12
- `mise`
- `uv`

The environment is defined through:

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

---

## Setup

### 1. Clone the repository

```bash
git clone https://github.com/25692308/graph-xgb-limited-data-augmentation
cd graph-xgb-limited-data-augmentation
```

### 2. Install mise tools

```bash
mise install
```

### 3. Synchronise the Python environment

```bash
mise exec -- uv sync --extra cpu
```

### 4. Verify the environment

```bash
mise exec -- uv run python --version
```

The development environment used Python 3.12.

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

---

## Running the Experiments

Run the notebooks in the following order:

1. `src/p00-data-preparation.ipynb`
2. `src/p01-data-pipeline.ipynb`
3. `src/p02-training-v8.ipynb`
4. `src/p02-v8-pystyle-load-with-visual.ipynb`
5. `src/p03_limited_data_experiment.ipynb`
6. `src/p04_conventional_augmentation.ipynb`
7. `src/p05_cvae_augmentation.ipynb`
8. `src/p06_downstream_augmentation_experiment.ipynb`
9. `src/p07_final_analysis.ipynb`

Later notebooks depend on artefacts produced by earlier stages.

---

## Reproducibility

The limited-data selection uses a fixed random seed:

```text
42
```

The downstream XGBoost cVAE evaluation uses:

```text
42, 52, 62
```

Across the limited-data experiments, the underlying graph and validation/test partitions are held fixed.

The dependency environment is locked using:

```text
uv.lock
```

The use of a fixed measurement-selection seed should be considered when interpreting the reported experimental variability.

---

## Source and Attribution

The baseline preprocessing, graph construction, and Graph-XGB modelling workflow are based on the original Graph-XGB research implementation:

> **Graph-XGB: A Hybrid GNN Framework for Outdoor-to-Indoor 5G Signal Reconstruction via Aerial-Only UAV RF Sensing**

This repository adapts the original workflow for a standalone research environment and extends it with:

- limited-measurement evaluation
- conventional data augmentation
- conditional VAE augmentation
- raw-feature vs latent-space augmentation analysis
- downstream CQI evaluation
- failure and synthetic-quality analysis

The original implementation and associated research remain the work of their respective authors.

---

## Research Context

This repository is maintained as part of the research project:

> **Generative AI-Enhanced Spatial-Temporal Inference for 3D Indoor 5G Coverage Mapping**

The work investigates whether generative augmentation can reduce the dependence of indoor 5G coverage reconstruction on extensive labelled indoor RF measurement collection.