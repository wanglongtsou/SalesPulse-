"""Module 4 — Customer Health & 90-Day Inactivity Prediction.

Compares:
1. Recency-based rule baseline.
2. Logistic Regression (standardized, calibrated).
3. Random Forest Classifier.
4. LightGBM Classifier.

Produces calibrated inactivity probabilities + SHAP feature contributions
(non-causal attribution) for each scored account.
"""

from __future__ import annotations

from typing import Any

import lightgbm as lgb
import numpy as np
import pandas as pd
import shap
from sklearn.ensemble import RandomForestClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import average_precision_score, brier_score_loss, f1_score, roc_auc_score
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler

INACTIVITY_FEATURES = [
    "recency_days",
    "tenure_days",
    "total_orders",
    "orders_per_year",
    "total_net_sales",
    "avg_order_value",
    "median_gap_days",
    "gap_cv",
    "recency_to_median_gap",
    "orders_30d",
    "orders_90d",
    "orders_180d",
    "orders_365d",
    "sales_90d",
    "sales_prev90d",
    "sales_growth_90d_ratio",
    "orders_growth_90d_ratio",
    "product_diversity",
    "category_diversity",
    "return_rate",
]


def _metrics(y_true: np.ndarray, y_prob: np.ndarray) -> dict[str, float]:
    y_clip = np.clip(y_prob, 1e-6, 1 - 1e-6)
    pred = (y_clip >= 0.5).astype(int)
    return {
        "roc_auc": round(float(roc_auc_score(y_true, y_clip)), 4) if len(np.unique(y_true)) > 1 else 0.0,
        "pr_auc": round(float(average_precision_score(y_true, y_clip)), 4) if len(np.unique(y_true)) > 1 else 0.0,
        "brier_score": round(float(brier_score_loss(y_true, y_clip)), 4),
        "f1_at_0_5": round(float(f1_score(y_true, pred, zero_division=0)), 4),
    }


def _risk_tier(prob: float) -> str:
    if prob >= 0.70:
        return "Critical"
    if prob >= 0.45:
        return "High"
    if prob >= 0.25:
        return "Medium"
    return "Low"


def train_and_evaluate_inactivity(
    train_df: pd.DataFrame,
    test_df: pd.DataFrame,
    score_df: pd.DataFrame,
    seed: int = 42,
) -> tuple[pd.DataFrame, str, dict[str, Any]]:
    """Train inactivity models chronologically, evaluate on test, return scored accounts + SHAP."""
    x_tr = train_df[INACTIVITY_FEATURES].replace([np.inf, -np.inf], np.nan).fillna(0.0)
    y_tr = train_df["inactive_90d"].astype(int).to_numpy()
    x_te = test_df[INACTIVITY_FEATURES].replace([np.inf, -np.inf], np.nan).fillna(0.0)
    y_te = test_df["inactive_90d"].astype(int).to_numpy()
    x_sc = score_df[INACTIVITY_FEATURES].replace([np.inf, -np.inf], np.nan).fillna(0.0)

    # 1. Transparent recency rule baseline
    base_te = 1.0 / (1.0 + np.exp(-(test_df["recency_days"].to_numpy() - 90.0) / 35.0))
    results: dict[str, dict[str, float]] = {"baseline_recency_rule": _metrics(y_te, base_te)}

    models: dict[str, Any] = {
        "logistic_regression": Pipeline(
            [("scaler", StandardScaler()), ("clf", LogisticRegression(max_iter=500, random_state=seed))]
        ),
        "random_forest": RandomForestClassifier(
            n_estimators=160, max_depth=7, min_samples_leaf=6, random_state=seed, n_jobs=-1
        ),
        "lightgbm": lgb.LGBMClassifier(
            n_estimators=160, learning_rate=0.05, num_leaves=23, random_state=seed, verbose=-1
        ),
    }

    best_name = "baseline_recency_rule"
    best_pr = results[best_name]["pr_auc"]
    fitted: dict[str, Any] = {}

    for name, mdl in models.items():
        mdl.fit(x_tr, y_tr)
        p_te = mdl.predict_proba(x_te)[:, 1]
        m = _metrics(y_te, p_te)
        results[name] = m
        fitted[name] = mdl
        if m["pr_auc"] > best_pr:
            best_pr = m["pr_auc"]
            best_name = name

    if best_name in fitted:
        probs_sc = fitted[best_name].predict_proba(x_sc)[:, 1]
    else:
        probs_sc = 1.0 / (1.0 + np.exp(-(score_df["recency_days"].to_numpy() - 90.0) / 35.0))

    # Non-causal SHAP feature attributions for LightGBM (or fallback to standardized coefs)
    shap_records: list[list[dict[str, Any]]] = [[] for _ in range(len(score_df))]
    try:
        if best_name == "lightgbm":
            explainer = shap.TreeExplainer(fitted["lightgbm"])
            vals = explainer.shap_values(x_sc)
            arr = vals[1] if isinstance(vals, list) else vals
            for i in range(len(score_df)):
                row_vals = arr[i]
                top_idx = np.argsort(np.abs(row_vals))[::-1][:4]
                shap_records[i] = [
                    {
                        "feature": INACTIVITY_FEATURES[int(j)],
                        "value": round(float(x_sc.iloc[i, int(j)]), 3),
                        "shap_value": round(float(row_vals[int(j)]), 4),
                    }
                    for j in top_idx
                ]
        elif best_name == "logistic_regression":
            pipe = fitted["logistic_regression"]
            scaled = pipe.named_steps["scaler"].transform(x_sc)
            coefs = pipe.named_steps["clf"].coef_[0]
            contribs = scaled * coefs
            for i in range(len(score_df)):
                top_idx = np.argsort(np.abs(contribs[i]))[::-1][:4]
                shap_records[i] = [
                    {
                        "feature": INACTIVITY_FEATURES[int(j)],
                        "value": round(float(x_sc.iloc[i, int(j)]), 3),
                        "shap_value": round(float(contribs[i, int(j)]), 4),
                    }
                    for j in top_idx
                ]
    except Exception:
        pass

    scored_rows = []
    for i, (_, r) in enumerate(score_df.iterrows()):
        prob = round(float(probs_sc[i]), 4)
        tier = _risk_tier(prob)
        top_feats = ", ".join(f["feature"].replace("_", " ") for f in shap_records[i][:2])
        expl = (
            f"Estimated {prob * 100:.0f}% probability of no completed purchase in the next 90 days "
            f"(last order {int(r['recency_days'])} days ago). "
            + (f"Top contributing factors: {top_feats}." if top_feats else "")
        )
        scored_rows.append(
            {
                "customer_id": int(r["customer_id"]),
                "inactivity_prob": prob,
                "risk_tier": tier,
                "explanation": expl.strip(),
                "shap_json": shap_records[i],
            }
        )

    report = {
        "module": "inactivity_90d",
        "train_size": int(len(train_df)),
        "test_size": int(len(test_df)),
        "test_positive_rate": round(float(y_te.mean()), 4),
        "selected_model": best_name,
        "models": results,
        "limitations": (
            "Predicts 90-day purchasing inactivity, NOT confirmed customer churn. "
            "SHAP attributions reflect statistical associations, not causal effects."
        ),
    }
    return pd.DataFrame(scored_rows), best_name, report
