# SalesPulse — Synthetic Model Evaluation Report (Phase 3)

- **Dataset:** `synthetic_lifesciences` v`1.0.0` (USD)
- **Reference Date (Live Scoring):** `2026-12-01`
- **Train Snapshots:** 2025-05-31, 2025-08-31, 2025-11-30
- **Untouched Test Snapshot:** `2026-08-31`

> **Disclosure:** Metrics below are computed on *synthetic* data with controlled behavioral
> patterns and must not be represented as real-world life sciences commercial performance.

## Module 2 — Reorder Prediction (30-Day Horizon)
- Selected model: **`random_forest`** (train n=21516, test n=7903, positive rate=0.3761)

| Model | ROC-AUC | PR-AUC | Brier Score |
| --- | ---: | ---: | ---: |
| `baseline_median_interval` | 0.5034 | 0.3398 | 0.3819 |
| `logistic_regression` | 0.7833 | 0.7038 | 0.1802 |
| `random_forest` | 0.7944 | 0.7129 | 0.1755 |
| `lightgbm` | 0.7831 | 0.6985 | 0.1795 |

Conditional timing baseline MAE: **29.21 days** (Median AE: **19.0 days**, n=5180).

## Module 4 — Customer Inactivity Risk (90-Day Horizon)
- Selected model: **`random_forest`** (train n=2680, test n=900, positive rate=0.1078)

| Model | ROC-AUC | PR-AUC | Brier Score | F1@0.5 |
| --- | ---: | ---: | ---: | ---: |
| `baseline_recency_rule` | 0.8688 | 0.5509 | 0.0811 | 0.5550 |
| `logistic_regression` | 0.9550 | 0.7433 | 0.0510 | 0.5658 |
| `random_forest` | 0.9721 | 0.8655 | 0.0369 | 0.7143 |
| `lightgbm` | 0.9650 | 0.8399 | 0.0385 | 0.7059 |

## Module 1 — Customer Segmentation (K-Means vs. RFM Baseline)
- Selected `k=4` | Silhouette: **0.3073** | Stability ARI: **1.0**

## Module 3 — Frequency & Anomaly Intelligence
- Evaluated accounts: **936** | Total alerts: **261** (positive: 111, negative: 150)

## Module 5 — Market Basket Analysis (FP-Growth)
- Total completed orders: **51206** | Rules retained: **59** | Top lift: **22.657**

## Module 6 — Next-Best-Product Recommendations
- Selected strategy: **`hybrid_cosine_popularity`** (evaluated on n=51 customers)

| Strategy | Precision@5 | Recall@5 | NDCG@5 | HitRate@5 | Coverage |
| --- | ---: | ---: | ---: | ---: | ---: |
| `popularity_baseline` | 0.0118 | 0.0203 | 0.0516 | 0.0588 | 0.0320 |
| `hybrid_cosine_popularity` | 0.0196 | 0.0595 | 0.0668 | 0.0980 | 0.4120 |
