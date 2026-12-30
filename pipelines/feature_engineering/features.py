"""Reusable, point-in-time-correct feature engineering for SalesPulse.

Works identically on Synthetic Life Sciences (USD) and UCI Online Retail II (GBP)
using standardized order/line DataFrames. Every feature at ``ref_date`` uses
EXCLUSIVELY rows with ``order_date <= ref_date``.
"""

from __future__ import annotations

from datetime import date, timedelta

import numpy as np
import pandas as pd


def build_customer_features(
    orders_df: pd.DataFrame,
    lines_df: pd.DataFrame,
    ref_date: date,
    customer_ids: list[int] | None = None,
) -> pd.DataFrame:
    """Build point-in-time customer-level behavioral features up to ``ref_date``.

    Expected columns:
    - orders_df: ``sales_order_id, customer_id, order_date (date), net_sales, is_cancellation``
    - lines_df: ``customer_id, product_id, category_id, order_date (date), quantity, net_sales, is_return``
    """
    ord_hist = orders_df.loc[
        (~orders_df["is_cancellation"]) & (orders_df["order_date"] <= ref_date)
    ].copy()
    line_hist = lines_df.loc[
        (lines_df["order_date"] <= ref_date) & (~lines_df["is_return"]) & (lines_df["quantity"] > 0)
    ].copy()

    if customer_ids is None:
        all_cids = sorted(ord_hist["customer_id"].dropna().unique().tolist())
    else:
        all_cids = list(customer_ids)
    base = pd.DataFrame({"customer_id": all_cids})

    if ord_hist.empty:
        return base

    ord_hist["days_ago"] = ord_hist["order_date"].apply(lambda d: (ref_date - d).days)
    ord_hist["net_sales"] = ord_hist["net_sales"].astype(float)

    # Lifetime aggregates
    life = (
        ord_hist.groupby("customer_id", as_index=False)
        .agg(
            first_order_date=("order_date", "min"),
            last_order_date=("order_date", "max"),
            total_orders=("sales_order_id", "nunique"),
            total_net_sales=("net_sales", "sum"),
            avg_order_value=("net_sales", "mean"),
            median_order_value=("net_sales", "median"),
            std_order_value=("net_sales", "std"),
        )
    )
    life["recency_days"] = life["last_order_date"].apply(lambda d: (ref_date - d).days)
    life["tenure_days"] = life["first_order_date"].apply(lambda d: max(1, (ref_date - d).days))
    life["std_order_value"] = life["std_order_value"].fillna(0.0)
    life["orders_per_year"] = life["total_orders"] / (life["tenure_days"] / 365.25)

    # Interpurchase interval stats per customer
    gap_rows = []
    for cid, grp in ord_hist.sort_values("order_date").groupby("customer_id", sort=False):
        dates = sorted(grp["order_date"].unique())
        if len(dates) >= 2:
            gaps = np.diff([d.toordinal() for d in dates]).astype(float)
            mean_g = float(np.mean(gaps))
            med_g = float(np.median(gaps))
            std_g = float(np.std(gaps))
            cv_g = std_g / mean_g if mean_g > 0 else 0.0
        else:
            mean_g, med_g, std_g, cv_g = np.nan, np.nan, np.nan, np.nan
        gap_rows.append(
            {
                "customer_id": cid,
                "mean_gap_days": mean_g,
                "median_gap_days": med_g,
                "std_gap_days": std_g,
                "gap_cv": cv_g,
                "recency_to_median_gap": (
                    ((ref_date - dates[-1]).days / max(1.0, med_g))
                    if not np.isnan(med_g)
                    else np.nan
                ),
            }
        )
    gaps_df = pd.DataFrame(gap_rows)

    # Trailing windows (30, 60, 90, 180, 365 days)
    feat = base.merge(life, on="customer_id", how="left").merge(gaps_df, on="customer_id", how="left")
    for w in (30, 60, 90, 180, 365):
        sub = ord_hist.loc[ord_hist["days_ago"] < w]
        agg = (
            sub.groupby("customer_id", as_index=False)
            .agg(
                **{
                    f"orders_{w}d": ("sales_order_id", "nunique"),
                    f"sales_{w}d": ("net_sales", "sum"),
                }
            )
        )
        feat = feat.merge(agg, on="customer_id", how="left")
        feat[f"orders_{w}d"] = feat[f"orders_{w}d"].fillna(0).astype(int)
        feat[f"sales_{w}d"] = feat[f"sales_{w}d"].fillna(0.0)

    # Prior 90d (days 90..179) for momentum/growth ratios
    prev90 = ord_hist.loc[(ord_hist["days_ago"] >= 90) & (ord_hist["days_ago"] < 180)]
    p90 = prev90.groupby("customer_id", as_index=False).agg(
        orders_prev90d=("sales_order_id", "nunique"),
        sales_prev90d=("net_sales", "sum"),
    )
    feat = feat.merge(p90, on="customer_id", how="left")
    feat["orders_prev90d"] = feat["orders_prev90d"].fillna(0).astype(int)
    feat["sales_prev90d"] = feat["sales_prev90d"].fillna(0.0)
    feat["sales_growth_90d_ratio"] = (feat["sales_90d"] - feat["sales_prev90d"]) / (
        feat["sales_prev90d"] + 100.0
    )
    feat["orders_growth_90d_ratio"] = (feat["orders_90d"] - feat["orders_prev90d"]) / (
        feat["orders_prev90d"] + 1.0
    )

    # Product & category diversity
    if not line_hist.empty:
        div = (
            line_hist.groupby("customer_id", as_index=False)
            .agg(
                product_diversity=("product_id", "nunique"),
                category_diversity=("category_id", "nunique"),
                total_units=("quantity", "sum"),
            )
        )
        feat = feat.merge(div, on="customer_id", how="left")
        feat["product_diversity"] = feat["product_diversity"].fillna(0).astype(int)
        feat["category_diversity"] = feat["category_diversity"].fillna(0).astype(int)
        feat["total_units"] = feat["total_units"].fillna(0).astype(int)
    else:
        feat["product_diversity"] = 0
        feat["category_diversity"] = 0
        feat["total_units"] = 0

    # Return rate across trailing history (all non-cancelled lines up to ref_date)
    all_l = lines_df.loc[lines_df["order_date"] <= ref_date]
    if not all_l.empty:
        ret = all_l.groupby("customer_id", as_index=False).agg(
            n_lines=("is_return", "size"),
            n_returns=("is_return", "sum"),
        )
        ret["return_rate"] = ret["n_returns"] / ret["n_lines"].clip(lower=1)
        feat = feat.merge(ret[["customer_id", "return_rate"]], on="customer_id", how="left")
        feat["return_rate"] = feat["return_rate"].fillna(0.0)
    else:
        feat["return_rate"] = 0.0

    feat["reference_date"] = ref_date
    return feat


def build_customer_product_features(
    lines_df: pd.DataFrame,
    ref_date: date,
    min_events: int = 2,
) -> pd.DataFrame:
    """Build point-in-time customer-product features for reorder prediction.

    Same-day completed purchases of the same (customer, product) collapse into
    one purchase event. Uses ONLY ``order_date <= ref_date``.
    """
    hist = lines_df.loc[
        (lines_df["order_date"] <= ref_date) & (~lines_df["is_return"]) & (lines_df["quantity"] > 0)
    ].copy()
    if hist.empty:
        return pd.DataFrame()

    hist["net_sales"] = hist["net_sales"].astype(float)
    events = (
        hist.groupby(["customer_id", "product_id", "category_id", "order_date"], as_index=False)
        .agg(quantity=("quantity", "sum"), net_sales=("net_sales", "sum"))
        .sort_values(["customer_id", "product_id", "order_date"])
    )

    rows = []
    for (cid, pid), grp in events.groupby(["customer_id", "product_id"], sort=False):
        n_ev = len(grp)
        if n_ev < min_events:
            continue
        dates = list(grp["order_date"])
        qtys = grp["quantity"].to_numpy(dtype=float)
        sales = grp["net_sales"].to_numpy(dtype=float)
        first_dt, last_dt = dates[0], dates[-1]
        days_since = (ref_date - last_dt).days
        rel_days = max(1, (ref_date - first_dt).days)

        gaps = np.diff([d.toordinal() for d in dates]).astype(float)
        med_gap = float(np.median(gaps))
        mean_gap = float(np.mean(gaps))
        std_gap = float(np.std(gaps))
        cv_gap = std_gap / mean_gap if mean_gap > 0 else 0.0
        last_gap = float(gaps[-1])
        cycle_progress = days_since / max(1.0, med_gap)
        annual_rate = n_ev / (rel_days / 365.25)

        cut90 = ref_date - timedelta(days=90)
        cut180 = ref_date - timedelta(days=180)
        ev_90d = sum(1 for d in dates if d > cut90)
        ev_180d = sum(1 for d in dates if d > cut180)

        rows.append(
            {
                "customer_id": int(cid),
                "product_id": int(pid),
                "category_id": int(grp["category_id"].iloc[0]),
                "reference_date": ref_date,
                "first_purchase_date": first_dt,
                "last_purchase_date": last_dt,
                "event_count": n_ev,
                "days_since_last": days_since,
                "relationship_days": rel_days,
                "median_interval_days": med_gap,
                "mean_interval_days": mean_gap,
                "std_interval_days": std_gap,
                "interval_cv": cv_gap,
                "last_interval_days": last_gap,
                "cycle_progress": cycle_progress,
                "days_overdue": days_since - med_gap,
                "annual_purchase_rate": annual_rate,
                "median_qty": float(np.median(qtys)),
                "qty_cv": float(np.std(qtys) / max(1e-6, np.mean(qtys))),
                "lifetime_net_sales": float(np.sum(sales)),
                "recent_90d_events": ev_90d,
                "recent_180d_events": ev_180d,
            }
        )

    return pd.DataFrame(rows)


def build_inactivity_labels(
    orders_df: pd.DataFrame,
    ref_date: date,
    horizon_days: int = 90,
) -> pd.DataFrame:
    """Binary label: 1 if customer makes NO completed purchase in ``(ref_date, ref_date + H]``."""
    end_date = ref_date + timedelta(days=horizon_days)
    future = orders_df.loc[
        (~orders_df["is_cancellation"])
        & (orders_df["order_date"] > ref_date)
        & (orders_df["order_date"] <= end_date)
    ]
    active_cids = set(future["customer_id"].dropna().unique().tolist())
    return pd.DataFrame({"customer_id": list(active_cids), "had_future_order": 1})


def build_reorder_labels(
    lines_df: pd.DataFrame,
    ref_date: date,
    horizon_days: int = 30,
) -> pd.DataFrame:
    """Binary reorder label in ``(ref_date, ref_date + H]`` + conditional days to next reorder."""
    future = lines_df.loc[
        (lines_df["order_date"] > ref_date) & (~lines_df["is_return"]) & (lines_df["quantity"] > 0)
    ]
    if future.empty:
        return pd.DataFrame(
            columns=["customer_id", "product_id", "reordered_in_horizon", "days_to_next_reorder"]
        )
    nxt = (
        future.groupby(["customer_id", "product_id"], as_index=False)["order_date"]
        .min()
        .rename(columns={"order_date": "next_order_date"})
    )
    nxt["days_to_next_reorder"] = nxt["next_order_date"].apply(lambda d: (d - ref_date).days)
    nxt["reordered_in_horizon"] = (nxt["days_to_next_reorder"] <= horizon_days).astype(int)
    return nxt[["customer_id", "product_id", "reordered_in_horizon", "days_to_next_reorder"]]
