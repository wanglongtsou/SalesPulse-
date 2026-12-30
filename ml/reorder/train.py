"""Module 2 — Reorder Intelligence (30-day binary classification + conditional timing).

Chronological evaluation compares:
1. Transparent Rule Baseline: expected reorder within 30d based on median interval.
2. Logistic Regression (standardized, L2-regularized).
3. Random Forest Classifier.
4. LightGBM Classifier.
"""

from __future__ import annotations

from typing import Any

import lightgbm as lgb
import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (
    average_precision_score,
    brier_score_loss,
    mean_absolute_error,
    median_absolute_error,
    roc_auc_score,
)
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler

REORDER_FEATURES = [
    "event_count",
    "days_since_last",
    "relationship_days",
    "median_interval_days",
    "mean_interval_days",
    "std_interval_days",
    "interval_cv",
    "last_interval_days",
    "cycle_progress",
    "days_overdue",
    "annual_purchase_rate",
    "median_qty",
    "qty_cv",
    "lifetime_net_sales",
    "recent_90d_events",
    "recent_180d_events",
]


def _clf_metrics(y_true: np.ndarray, y_prob: np.ndarray) -> dict[str, float]:
    y_prob_clip = np.clip(y_prob, 1e-6, 1 - 1e-6)
    roc = float(roc_auc_score(y_true, y_prob_clip)) if len(np.unique(y_true)) > 1 else 0.0
    pr = float(average_precision_score(y_true, y_prob_clip)) if len(np.unique(y_true)) > 1 else 0.0
    brier = float(brier_score_loss(y_true, y_prob_clip))
    return {
        "roc_auc": round(roc, 4),
        "pr_auc": round(pr, 4),
        "brier_score": round(brier, 4),
    }


def train_and_evaluate_reorder(
    train_df: pd.DataFrame,
    test_df: pd.DataFrame,
    score_df: pd.DataFrame,
    seed: int = 42,
) -> tuple[pd.Series, str, dict[str, Any]]:
    """Train baseline + ML models on chronological train split, evaluate on test, score live."""
    x_tr = train_df[REORDER_FEATURES].replace([np.inf, -np.inf], np.nan).fillna(0.0)
    y_tr = train_df["reordered_in_horizon"].astype(int).to_numpy()
    x_te = test_df[REORDER_FEATURES].replace([np.inf, -np.inf], np.nan).fillna(0.0)
    y_te = test_df["reordered_in_horizon"].astype(int).to_numpy()
    x_sc = score_df[REORDER_FEATURES].replace([np.inf, -np.inf], np.nan).fillna(0.0)

    # 1. Transparent median-interval rule baseline (continuous score mapped monotonically from cycle_progress)
    base_raw = (1.0 - np.abs(test_df["cycle_progress"].fillna(0.0) - 1.0)).clip(0.0, 1.0)
    # Use smooth logistic transform of days_until around 30d window
    days_until_te = test_df["median_interval_days"] - test_df["days_since_last"]
    base_prob_te = 1.0 / (1.0 + np.exp((days_until_te.to_numpy() - 15.0) / 18.0))
    results: dict[str, dict[str, float]] = {
        "baseline_median_interval": _clf_metrics(y_te, base_prob_te),
    }
    _ = base_raw

    # Conditional timing baseline metrics (where a future reorder actually occurred)
    cond = test_df.dropna(subset=["days_to_next_reorder"]).copy()
    cond["pred_days"] = (cond["median_interval_days"] - cond["days_since_last"]).clip(lower=1.0)
    timing_metrics = {
        "sample_size_reordered": int(len(cond)),
        "baseline_mae_days": round(
            float(mean_absolute_error(cond["days_to_next_reorder"], cond["pred_days"])), 2
        )
        if len(cond)
        else 0.0,
        "baseline_median_ae_days": round(
            float(median_absolute_error(cond["days_to_next_reorder"], cond["pred_days"])), 2
        )
        if len(cond)
        else 0.0,
        "note": "Conditional on a future reorder occurring (right-censored pairs excluded).",
    }

    models: dict[str, Any] = {
        "logistic_regression": Pipeline(
            [
                ("scaler", StandardScaler()),
                ("clf", LogisticRegression(max_iter=500, random_state=seed)),
            ]
        ),
        "random_forest": RandomForestClassifier(
            n_estimators=160,
            max_depth=8,
            min_samples_leaf=8,
            random_state=seed,
            n_jobs=-1,
        ),
        "lightgbm": lgb.LGBMClassifier(
            n_estimators=180,
            learning_rate=0.05,
            num_leaves=31,
            subsample_for_bin=50000,
            random_state=seed,
            verbose=-1,
        ),
    }

    best_name = "baseline_median_interval"
    best_pr = results[best_name]["pr_auc"]
    fitted_models: dict[str, Any] = {}

    for name, mdl in models.items():
        mdl.fit(x_tr, y_tr)
        prob_te = mdl.predict_proba(x_te)[:, 1]
        metrics = _clf_metrics(y_te, prob_te)
        results[name] = metrics
        fitted_models[name] = mdl
        if metrics["pr_auc"] > best_pr:
            best_pr = metrics["pr_auc"]
            best_name = name

    if best_name in fitted_models:
        scored_probs = pd.Series(
            np.round(fitted_models[best_name].predict_proba(x_sc)[:, 1], 4),
            index=score_df.index,
        )
    else:
        days_until_sc = score_df["median_interval_days"] - score_df["days_since_last"]
        scored_probs = pd.Series(
            np.round(1.0 / (1.0 + np.exp((days_until_sc.to_numpy() - 15.0) / 18.0)), 4),
            index=score_df.index,
        )

    report = {
        "module": "reorder_30d",
        "train_size": int(len(train_df)),
        "test_size": int(len(test_df)),
        "test_positive_rate": round(float(y_te.mean()), 4),
        "selected_model": best_name,
        "models": results,
        "conditional_timing": timing_metrics,
        "limitations": (
            "Applies only to customer-product pairs with >=2 historical purchase events. "
            "Timing error is conditional on a future reorder occurring within observed history."
        ),
    }
    return scored_probs, best_name, report
