"""Module 3 — Purchase Frequency & Anomaly Intelligence.

Combines transparent robust statistical deviations (MAD z-score / period-over-period
spending & order changes) with an Isolation Forest benchmark. Distinguishes
positive growth signals from negative purchasing deviations.
"""

from __future__ import annotations

from typing import Any

import numpy as np
import pandas as pd
from sklearn.ensemble import IsolationForest
from sklearn.preprocessing import StandardScaler

ANOMALY_FEATURES = [
    "recency_to_median_gap",
    "sales_growth_90d_ratio",
    "orders_growth_90d_ratio",
    "orders_90d",
    "sales_90d",
    "gap_cv",
]


def detect_anomalies(
    cust_features: pd.DataFrame,
    robust_z_threshold: float = 2.5,
    contamination: float = 0.08,
    seed: int = 42,
) -> tuple[pd.DataFrame, dict[str, Any]]:
    """Detect positive growth and negative deviation alerts on customer behavioral snapshots.

    Note: Isolation Forest scores are unsupervised anomaly indicators,
    NOT calibrated probabilities.
    """
    df = cust_features.dropna(subset=["total_orders"]).copy()
    df = df.loc[df["total_orders"] >= 3].copy()
    if df.empty:
        return pd.DataFrame(), {"alerts_count": 0}

    # 1. Transparent statistical signals (90d vs prior 90d & recency cycle ratio)
    x_mat = df[ANOMALY_FEATURES].replace([np.inf, -np.inf], np.nan).fillna(0.0)
    scaler = StandardScaler()
    x_scaled = scaler.fit_transform(x_mat)

    iso = IsolationForest(contamination=contamination, random_state=seed)
    iso_pred = iso.fit_predict(x_scaled)
    iso_score = -iso.decision_function(x_scaled)  # higher = more anomalous
    df["iso_anomaly"] = iso_pred == -1
    df["iso_score"] = iso_score

    # Robust z-score of sales_growth_90d_ratio
    sg = df["sales_growth_90d_ratio"].fillna(0.0)
    med_sg = float(np.median(sg))
    mad_sg = float(np.median(np.abs(sg - med_sg))) * 1.4826 + 1e-6
    df["sales_robust_z"] = (sg - med_sg) / mad_sg

    alerts: list[dict[str, Any]] = []
    for row in df.to_dict("records"):
        cid = int(row["customer_id"])
        ratio = float(row["recency_to_median_gap"]) if pd.notna(row["recency_to_median_gap"]) else 0.0
        s90 = float(row["sales_90d"])
        sprev = float(row["sales_prev90d"])
        z = float(row["sales_robust_z"])
        iso_flag = bool(row["iso_anomaly"])
        iso_val = round(float(row["iso_score"]), 3)

        if ratio >= 2.2 and float(row["recency_days"]) >= 60:
            sev = "high" if ratio >= 3.2 else "medium"
            alerts.append(
                {
                    "customer_id": cid,
                    "anomaly_type": "Longer-Than-Expected Gap",
                    "direction": "negative",
                    "severity": sev,
                    "observed_value": round(float(row["recency_days"]), 1),
                    "expected_value": round(float(row["median_gap_days"] or 0.0), 1),
                    "deviation_score": round(ratio, 2),
                    "explanation": (
                        f"Last order was {int(row['recency_days'])} days ago, which is {ratio:.1f}x "
                        f"this account's typical {float(row['median_gap_days'] or 0):.0f}-day interval."
                    ),
                    "evidence_json": {"method": "cycle_ratio_rule", "iso_score": iso_val},
                }
            )
        elif sprev >= 500.0 and s90 >= sprev * 1.40 and (z >= robust_z_threshold * 0.6 or iso_flag):
            pct = (s90 - sprev) / sprev * 100.0
            alerts.append(
                {
                    "customer_id": cid,
                    "anomaly_type": "Spending Growth Surge",
                    "direction": "positive",
                    "severity": "high" if pct >= 80 else "medium",
                    "observed_value": round(s90, 2),
                    "expected_value": round(sprev, 2),
                    "deviation_score": round(z, 2),
                    "explanation": (
                        f"Trailing 90-day spend (${s90:,.0f}) is {pct:.0f}% above the prior "
                        f"90-day period (${sprev:,.0f}). Potential expansion opportunity."
                    ),
                    "evidence_json": {"method": "robust_z_and_iforest", "iso_score": iso_val},
                }
            )
        elif sprev >= 500.0 and s90 <= sprev * 0.55 and (z <= -robust_z_threshold * 0.6 or iso_flag):
            pct = (sprev - s90) / sprev * 100.0
            alerts.append(
                {
                    "customer_id": cid,
                    "anomaly_type": "Spending Decline",
                    "direction": "negative",
                    "severity": "high" if pct >= 70 else "medium",
                    "observed_value": round(s90, 2),
                    "expected_value": round(sprev, 2),
                    "deviation_score": round(z, 2),
                    "explanation": (
                        f"Trailing 90-day spend (${s90:,.0f}) is {pct:.0f}% below the prior "
                        f"90-day period (${sprev:,.0f}). Review account purchasing needs."
                    ),
                    "evidence_json": {"method": "robust_z_and_iforest", "iso_score": iso_val},
                }
            )

    alerts_df = pd.DataFrame(alerts)
    meta: dict[str, Any] = {
        "customers_evaluated": int(len(df)),
        "isolation_forest_flagged": int(df["iso_anomaly"].sum()),
        "alerts_total": int(len(alerts_df)),
        "positive_alerts": int((alerts_df["direction"] == "positive").sum()) if not alerts_df.empty else 0,
        "negative_alerts": int((alerts_df["direction"] == "negative").sum()) if not alerts_df.empty else 0,
        "limitations": (
            "Anomalies indicate statistical deviations from historical patterns, not proof of "
            "a business issue. Isolation Forest scores are uncalibrated rankings, not probabilities."
        ),
    }
    return alerts_df, meta
