# Guided 3–5 Minute Demo Walkthrough (`DEMO_WALKTHROUGH.md`)

> *Disclosure:* SalesPulse is an independent predictive sales intelligence demonstration using synthetic life sciences data (USD) and publicly available transactional data (GBP). It is not affiliated with any former employer.

1. **Select a Representative (`/`, ~20 sec)**
   - Point out the four fictional personas and exact 1,000-account industry allocation (`REP-01` Alex Morgan, `REP-02` Jordan Chen, `REP-03` Morgan Patel, `REP-04` Taylor Brooks). Click **Alex Morgan** (Academic & Research).
2. **Executive Portfolio Overview (`/dashboard`, ~40 sec)**
   - Highlight strictly scoped KPIs (USD), the 18-month revenue trend, industry breakdown, and Top-5 leaderboards. Toggle the **Industry** filter to show live cascading recalculation.
3. **Explainable Reorder Intelligence (`/reorders`, ~45 sec)**
   - Filter by `Contact Now` and `Re-engage`. Explain how cadence-aware rules prevent long-cycle accounts from triggering false urgent alerts, paired with real ML **30d Prob.** (`random_forest`, PR-AUC `0.7129`).
4. **Account Drill-Down (`/customers/[id]`, ~40 sec)**
   - Click any high-priority account to inspect RFM segment, recent orders, product purchase cycles, and recommended actions.
5. **Frequency Deviations & Inactivity Risk (`/frequency`, ~40 sec)**
   - Toggle between **Growth surges** (expansion opportunities) and **Deviations / declines**. Scroll to the Top-10 **90-day inactivity risk** list with non-causal SHAP explanations.
6. **Cross-Sell & Market Basket (`/recommendations`, ~40 sec)**
   - Show customer-specific cross-sell recommendations (strictly excluding already-purchased products) and the **FP-Growth** association rules (`Support`, `Confidence`, `Lift`). Emphasize that confidence is observed co-occurrence, not causal probability.
7. **Simulated Action Workflow (`/actions`, ~30 sec)**
   - Change an action's workflow status and note the toast confirming it stays isolated to your visitor session.
8. **Analytical Rigor (`/models` & `/benchmark`, ~60 sec)**
   - Open **Model Insights** for synthetic USD baseline comparisons, then switch to **Benchmark Lab (GBP)** to show the exact same pipeline evaluated on **1.07M real-world UCI Online Retail II rows**—highlighting that regularized **Logistic Regression** outperformed RF & LightGBM on real-world inactivity PR-AUC!
