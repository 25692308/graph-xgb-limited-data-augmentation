# Experimental Design

## 1. Study Objective

This study investigates the effect of limited labelled indoor measurements
on Graph-XGB performance for 3D indoor 5G signal reconstruction.

The experiment establishes a controlled limited-data baseline that will
subsequently be used to evaluate whether conventional and generative data
augmentation methods can mitigate performance degradation caused by
measurement scarcity.

The main research question is:

> How does Graph-XGB performance change when labelled indoor training
> measurements are limited, and can data augmentation mitigate the
> resulting performance degradation?

---

## 2. Baseline Framework

The study uses Graph-XGB as the baseline modelling framework.

The baseline pipeline consists of:

1. RF measurement preprocessing and calibration
2. 3D graph construction
3. Graph Attention Network-based spatial feature encoding
4. PCA-based embedding compression
5. Target-specific XGBoost regression

The baseline implementation is reproduced using the original Graph-XGB
workflow with repository-path adjustments required for the standalone
research repository.

No intentional changes are made to the baseline preprocessing, graph
construction, GNN architecture, PCA configuration, or target-specific
XGBoost hyperparameters during baseline reproduction.

---

## 3. Dataset and Graph Structure

The reproduced graph contains:

| Component | Count |
|---|---:|
| Total nodes | 613 |
| External nodes | 229 |
| Internal nodes | 384 |
| Directed edges | 9,668 |

The internal nodes are partitioned as follows:

| Partition | Nodes |
|---|---:|
| Training | 268 |
| Validation | 58 |
| Test | 58 |

The external nodes provide RF boundary information for outdoor-to-indoor
signal reconstruction.

The internal training nodes provide labelled indoor measurements used for
model fitting.

The validation and test partitions are retained across the limited-data
experiments.

---

## 4. Prediction Targets

The following five RF parameters are evaluated:

- RSSI
- RSRP
- RSRQ
- SNR
- CQI

All five targets are retained to maintain consistency with the Graph-XGB
baseline.

Particular attention will be given to RSSI and CQI in the subsequent
augmentation experiments because they represent key research targets of
the broader project.

---

## 5. Limited-Data Scenarios

Measurement scarcity is simulated by progressively reducing the number
of labelled internal training nodes.

The experimental conditions are:

| Scenario | Training Ratio | Training Nodes | Validation Nodes | Test Nodes |
|---|---:|---:|---:|---:|
| Full | 100% | 268 | 58 | 58 |
| Limited-75 | 75% | 201 | 58 | 58 |
| Limited-50 | 50% | 134 | 58 | 58 |
| Limited-25 | 25% | 67 | 58 | 58 |

Only the training measurements are reduced.

The validation and test sets remain unchanged so that performance can be
compared under consistent evaluation conditions.

---

## 6. Reproducibility

The experiments use a fixed random seed:

```text
SEED = 42
```

The same underlying graph structure, validation partition, and test
partition are used across the limited-data conditions.
The project environment is managed using:
mise
uv
pyproject.toml
uv.lock
This configuration is intended to support reproducible execution of the
experimental pipeline.

## 7. Baseline Model Configuration
The reproduced Graph-XGB v8 experiment uses the following GNN
configuration:
Parameter	Value
Hidden dimension	32
Attention heads	4
Dropout	0.3
Learning rate	0.001
Weight decay	0.01
Maximum epochs	3000
Early stopping patience	300
The learned node embeddings are compressed using PCA with:
PCA components = 10
Independent XGBoost regressors are then trained for each RF target.
The baseline hyperparameters are retained during the limited-data
experiments so that the primary manipulated factor is the amount of
available labelled training data.

## 8. Evaluation Metrics
Model performance is evaluated using:
Coefficient of Determination (R²)
Root Mean Squared Error (RMSE)
Additional error metrics may be reported where required for comparison
with the baseline study.
Performance is evaluated separately for:
RSSI
RSRP
RSRQ
SNR
CQI

## 9. Experimental Procedure
The experimental workflow is:
Data preparation
        ↓
Graph construction
        ↓
Full-data Graph-XGB baseline reproduction
        ↓
Limited training-data generation
        ↓
Graph-XGB training under each data condition
        ↓
Evaluation on the fixed test partition
        ↓
Comparison across training-data ratios
The current limited-data experiments establish the reference performance
against which subsequent augmentation methods will be compared.

## 10. Planned Augmentation Comparison
Subsequent experiments will extend the limited-data baseline using:
Conventional augmentation or resampling methods
Conditional Variational Autoencoder (cVAE)-based augmentation
The planned comparison is:
Experimental Group	Description
Full baseline	Graph-XGB trained using all available training measurements
Limited baseline	Graph-XGB trained using reduced real measurements
Conventional augmentation	Limited real measurements plus conventional augmentation
cVAE augmentation	Limited real measurements plus synthetic samples generated by a conditional VAE
The validation and test partitions will remain unchanged across these
comparisons.

## 11. Comparison Principle
The primary comparison will examine whether augmentation improves
performance relative to the corresponding limited-data baseline.
For example:
25% real measurements
        vs
25% real measurements + augmentation
rather than comparing an augmented 25% experiment only against the
100% full-data baseline.
The full-data model will remain the reference performance ceiling for the
available dataset.
This design enables the effect of augmentation to be separated from the
effect of simply having more real labelled measurements.

## 12. Expected Analysis
The analysis will examine:
degradation in predictive performance as real training measurements decrease;
differences in sensitivity among RF targets;
the extent to which augmentation recovers lost performance;
whether synthetic augmentation provides benefits beyond conventional
augmentation or resampling;
the behaviour of RSSI and CQI under severe measurement scarcity.

## 13. Current Scope
The current experiments use data from the existing Graph-XGB building
dataset.
Therefore, the present evaluation investigates reconstruction and
limited-data behaviour within the available building and measurement
campaign.
Cross-building generalisation is not evaluated in the current Week 3
experimental setup.

## 14. Current Project Stage
At the completion of the limited-data setup:
the Graph-XGB preprocessing pipeline has been reproduced;
the graph construction pipeline has been reproduced;
the Graph-XGB v8 baseline has been reproduced;
baseline evaluation has been verified;
limited-data experiments have been executed;
limited-data results have been exported for subsequent analysis.
The next experimental stage will investigate augmentation methods under
the same limited-data conditions.