# SalesPulse — Applied Analytics Case Study (`CASE_STUDY.md`)

## Business Problem
B2B life sciences sales representatives manage hundreds of recurring consumable accounts across varied purchasing cadences (monthly lab supplies, quarterly production reagents, seasonal academic grants, and irregular public-sector procurement). Static historical dashboards leave reps reacting *after* orders are missed.

## Analytical Solution
SalesPulse integrates six independently evaluated modules into a single prioritized action workflow:
1. **Customer Segmentation** (RFM quintiles vs. K-Means clustering)
2. **30-Day Reorder Prediction** (median-interval rule vs. Logistic Regression, Random Forest, LightGBM)
3. **Purchase Frequency & Anomaly Intelligence** (robust z-score/MAD + Isolation Forest distinguishing growth surges from negative deviations)
4. **90-Day Inactivity Risk** (recency baseline vs. Logistic Regression, Random Forest, LightGBM + non-causal SHAP attributions)
5. **Market Basket Analysis** (FP-Growth pair-wise association rules)
6. **Next-Best-Product Cross-Selling** (popularity baseline vs. cosine co-purchase hybrid, excluding already-purchased SKUs)

## Key Finding: Model Complexity ≠ Model Quality
On **Synthetic Life Sciences (USD)**, Random Forest narrowly outperformed LightGBM and Logistic Regression on both 30-day reorder (`PR-AUC 0.7129`) and 90-day inactivity (`PR-AUC 0.8655`). On real-world **UCI Online Retail II (GBP, `n=3,334` test customers)**, however, **regularized Logistic Regression** achieved the best PR-AUC (`0.6668`) and Brier Score (`0.2151`) for 90-day inactivity—beating both Random Forest and LightGBM. Because SalesPulse enforces metric-driven selection against transparent baselines, it promoted Logistic Regression automatically rather than defaulting to a more complex model.

## Engineering Integrity Highlights
- **Leakage Prevention:** All features strictly slice `order_date <= ref_date`, verified by automated unit tests.
- **Physical Ground-Truth Firewall:** Simulation labels live in PostgreSQL schema `sim_truth` and are excluded from the exported read-only SQLite demo snapshot (`scripts/export_demo.py` asserts absence of forbidden tables).
- **Authorization:** Representative scope is resolved from signed `HttpOnly` session cookies and enforced inside SQL queries (cross-rep IDOR tests pass).

## Known Limitations
- Synthetic results demonstrate pipeline behavior under controlled assumptions and cannot be extrapolated to real commercial uplift.
- UCI Online Retail II reflects UK online gift retail (GBP), not life sciences B2B purchasing.
- Inactivity predictions estimate 90-day purchase absence, not confirmed churn; SHAP values reflect statistical association, not causality.
