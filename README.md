# Graph-XGB under Limited Indoor Measurements

## Project Overview

This research investigates whether data augmentation can improve
Graph-XGB-based 3D indoor 5G signal reconstruction when labelled
indoor measurements are limited.

The study first reproduces the Graph-XGB baseline and then evaluates
model performance under progressively reduced indoor training data.
Conventional augmentation and conditional Variational Autoencoder
(cVAE)-based augmentation will subsequently be compared.

## Research Objectives

1. Reproduce and validate the original Graph-XGB baseline.
2. Evaluate Graph-XGB under limited indoor training measurements.
3. Compare conventional augmentation with generative augmentation.
4. Investigate whether synthetic data improves RSSI and CQI prediction.

## Baseline Dataset

The reproduced Graph-XGB dataset contains:

- 613 total nodes
- 229 external nodes
- 384 internal nodes
- 268 training internal nodes
- 58 validation internal nodes
- 58 test internal nodes
- 9,668 directed graph edges

## Limited-Data Scenarios

Training data availability will be evaluated at:

- 100%: 268 training nodes
- 75%: 201 training nodes
- 50%: 134 training nodes
- 25%: 67 training nodes

The validation and test sets remain fixed across all experiments.

## Evaluation Metrics

Performance will be evaluated using:

- R²
- RMSE
- MAE

for:

- RSSI
- RSRP
- RSRQ
- SNR
- CQI

## Current Progress

### Week 3

- [x] Graph-XGB environment configured
- [x] Original preprocessing pipeline executed
- [x] Graph structure verified
- [x] Baseline model reproduced
- [x] Baseline dataset split verified
- [x] Limited-data experimental scenarios defined
- [ ] Limited-data experiments
- [ ] Conventional augmentation
- [ ] cVAE augmentation