"""Module 1 — Customer Segmentation (RFM Baseline vs. K-Means Clustering)."""

from __future__ import annotations

from typing import Any

import numpy as np
import pandas as pd
from sklearn.cluster import KMeans
from sklearn.metrics import adjusted_rand_score, silhouette_score
from sklearn.preprocessing import StandardScaler

CLUSTER_FEATURES = [
    "recency_days",
    "total_orders",
    "total_net_sales",
    "product_diversity",
    "tenure_days",
    "sales_growth_90d_ratio",
]


def _describe_clusters(df: pd.DataFrame, label_col: str) -> dict[int, str]:
    """Assign descriptive labels AFTER inspecting actual cluster centroids."""
    summary = df.groupby(label_col).agg(
        rec=("recency_days", "median"),
        freq=("total_orders", "median"),
        mon=("total_net_sales", "median"),
        growth=("sales_growth_90d_ratio", "median"),
    )
    labels: dict[int, str] = {}
    used: set[str] = set()
    # Rank by monetary desc & recency asc
    for cid, row in summary.iterrows():
        c = int(cid)
        if row["rec"] > summary["rec"].median() * 1.6:
            name = "Previously Valuable Inactive" if row["mon"] >= summary["mon"].median() else "Dormant Low-Volume"
        elif row["mon"] >= summary["mon"].quantile(0.75) and row["freq"] >= summary["freq"].median():
            name = "High-Value Recurring"
        elif row["growth"] >= summary["growth"].quantile(0.75):
            name = "Growing Accounts"
        elif row["freq"] >= summary["freq"].median():
            name = "Steady Loyal Core"
        else:
            name = "Occasional Purchasers"
        if name in used:
            name = f"{name} (Cluster {c})"
        used.add(name)
        labels[c] = name
    return labels


def fit_and_evaluate_segmentation(
    cust_features: pd.DataFrame,
    seed: int = 42,
) -> tuple[pd.DataFrame, dict[str, Any]]:
    """Compare K-Means (k=4,5,6) on standardized behavioral features and select best k."""
    df = cust_features.dropna(subset=["recency_days", "total_orders"]).copy()
    x_raw = df[CLUSTER_FEATURES].fillna(0.0).copy()
    for col in ("recency_days", "total_orders", "total_net_sales"):
        x_raw[col] = np.log1p(x_raw[col].clip(lower=0.0))

    scaler = StandardScaler()
    x_scaled = scaler.fit_transform(x_raw)

    k_scores: dict[str, float] = {}
    best_k = 5
    best_sil = -1.0
    best_labels = np.zeros(len(df), dtype=int)

    for k in (4, 5, 6):
        km = KMeans(n_clusters=k, n_init=20, random_state=seed)
        lbl = km.fit_predict(x_scaled)
        sil = float(silhouette_score(x_scaled, lbl))
        k_scores[f"k={k}"] = round(sil, 4)
        if sil > best_sil:
            best_sil = sil
            best_k = k
            best_labels = lbl

    # Stability check across alternate random seed
    km_alt = KMeans(n_clusters=best_k, n_init=20, random_state=seed + 99)
    alt_labels = km_alt.fit_predict(x_scaled)
    stability_ari = float(adjusted_rand_score(best_labels, alt_labels))

    df["cluster_id"] = best_labels
    name_map = _describe_clusters(df, "cluster_id")
    df["segment_label"] = df["cluster_id"].map(name_map)

    cluster_sizes = df["segment_label"].value_counts().to_dict()
    metrics = {
        "selected_k": best_k,
        "silhouette_by_k": k_scores,
        "best_silhouette": round(best_sil, 4),
        "stability_ari": round(stability_ari, 4),
        "cluster_sizes": cluster_sizes,
        "sample_size": int(len(df)),
        "limitations": (
            "Cluster labels are post-hoc descriptions of centroid characteristics, "
            "not ground-truth categories. K-Means assumes roughly spherical clusters."
        ),
    }
    return df[["customer_id", "cluster_id", "segment_label"]], metrics
