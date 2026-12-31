"""Independent chronological benchmark on UCI Online Retail II (GBP).

Reuses the exact same Phase 3 feature & ML modules as Synthetic Life Sciences,
kept 100% isolated in GBP with zero fictional industries, reps, or COGS.
Historical backtest reference date: 2011-08-31 (90-day evaluation window).
"""

from __future__ import annotations

import argparse
import json
from datetime import date
from pathlib import Path
from typing import Any

import pandas as pd

from ml.anomaly.train import detect_anomalies
from ml.inactivity.train import train_and_evaluate_inactivity
from ml.market_basket.train import mine_association_rules
from ml.recommendations.train import build_and_evaluate_recommendations
from ml.reorder.train import train_and_evaluate_reorder
from ml.segmentation.train import fit_and_evaluate_segmentation
from pipelines.feature_engineering.features import (
    build_customer_features,
    build_customer_product_features,
    build_inactivity_labels,
    build_reorder_labels,
)


def run_uci_benchmark(
    parquet_path: Path = Path("data/processed/uci/uci_customer_clean.parquet"),
    report_dir: Path = Path("reports/model_evaluation"),
    seed: int = 42,
) -> dict[str, Any]:
    if not parquet_path.exists():
        raise FileNotFoundError(
            f"{parquet_path} not found. Run `uv run python -m pipelines.ingestion.uci_adapter` first."
        )

    raw = pd.read_parquet(parquet_path)
    # Map standardized UCI columns to shared SalesPulse feature schema
    inv_codes = {code: idx for idx, code in enumerate(sorted(raw["invoice"].unique()), start=1)}
    sku_codes = {sku: idx for idx, sku in enumerate(sorted(raw["stock_code"].unique()), start=1)}

    raw["sales_order_id"] = raw["invoice"].map(inv_codes).astype(int)
    raw["product_id"] = raw["stock_code"].map(sku_codes).astype(int)
    raw["category_id"] = 0  # UCI has no product category hierarchy; never invent one
    raw["is_return"] = raw["quantity"] < 0
    raw["net_sales"] = raw["line_total_gbp"].astype(float)

    orders_df = (
        raw.groupby(["sales_order_id", "customer_id", "order_date", "is_cancellation"], as_index=False)
        .agg(net_sales=("net_sales", "sum"))
    )
    lines_df = raw.loc[~raw["is_cancellation"]][
        ["sales_order_id", "customer_id", "product_id", "category_id", "order_date", "quantity", "net_sales", "is_return"]
    ].copy()

    # Chronological splits inside UCI window (2009-12-01 to 2011-12-09)
    train_snaps = [date(2010, 11, 30), date(2011, 2, 28), date(2011, 5, 31)]
    test_snap = date(2011, 8, 31)  # Backtest snapshot: 90d horizon ends 2011-11-29

    # Segmentation & Anomalies at backtest snapshot
    cf_test = build_customer_features(orders_df, lines_df, test_snap)
    _, seg_metrics = fit_and_evaluate_segmentation(cf_test, seed=seed)
    _, anom_metrics = detect_anomalies(cf_test, seed=seed)

    # Reorder (30d)
    r_train_parts = []
    for snap in train_snaps:
        cp = build_customer_product_features(lines_df, snap, min_events=2)
        lbl = build_reorder_labels(lines_df, snap, horizon_days=30)
        m = cp.merge(lbl, on=["customer_id", "product_id"], how="left")
        m["reordered_in_horizon"] = m["reordered_in_horizon"].fillna(0).astype(int)
        r_train_parts.append(m)
    r_train = pd.concat(r_train_parts, ignore_index=True)

    cp_test = build_customer_product_features(lines_df, test_snap, min_events=2)
    lbl_test = build_reorder_labels(lines_df, test_snap, horizon_days=30)
    r_test = cp_test.merge(lbl_test, on=["customer_id", "product_id"], how="left")
    r_test["reordered_in_horizon"] = r_test["reordered_in_horizon"].fillna(0).astype(int)

    _, _, reorder_report = train_and_evaluate_reorder(r_train, r_test, cp_test, seed=seed)

    # Inactivity (90d)
    i_train_parts = []
    for snap in train_snaps:
        cf = build_customer_features(orders_df, lines_df, snap)
        cf = cf.loc[(cf["total_orders"] >= 2) & (cf["recency_days"] <= 365)].copy()
        fut = build_inactivity_labels(orders_df, snap, horizon_days=90)
        m = cf.merge(fut, on="customer_id", how="left")
        m["inactive_90d"] = (m["had_future_order"].fillna(0) == 0).astype(int)
        i_train_parts.append(m)
    i_train = pd.concat(i_train_parts, ignore_index=True)

    cf_elig_test = cf_test.loc[(cf_test["total_orders"] >= 2) & (cf_test["recency_days"] <= 365)].copy()
    fut_test = build_inactivity_labels(orders_df, test_snap, horizon_days=90)
    i_test = cf_elig_test.merge(fut_test, on="customer_id", how="left")
    i_test["inactive_90d"] = (i_test["had_future_order"].fillna(0) == 0).astype(int)

    _, _, inact_report = train_and_evaluate_inactivity(i_train, i_test, cf_elig_test, seed=seed)

    # Market Basket & Next-Best-Product
    _, basket_report = mine_association_rules(lines_df, test_snap, min_support=0.01, min_confidence=0.2, min_lift=2.0)
    _, rec_report = build_and_evaluate_recommendations(
        lines_df, ref_date=test_snap, eval_ref_date=test_snap, top_k=5, horizon_days=90
    )

    report: dict[str, Any] = {
        "dataset": "UCI Online Retail II",
        "currency": "GBP",
        "license": "CC BY 4.0 (Daqing Chen, 2012, DOI: 10.24432/C5CG6D)",
        "train_snapshots": [d.isoformat() for d in train_snaps],
        "backtest_snapshot": test_snap.isoformat(),
        "disclosure": (
            "Real-world commercial transaction benchmark (GBP). Performance on UCI Online Retail II "
            "must NOT be represented as proof of equivalent performance in the life sciences industry."
        ),
        "modules": {
            "segmentation": seg_metrics,
            "reorder_30d": reorder_report,
            "anomaly": anom_metrics,
            "inactivity_90d": inact_report,
            "market_basket": basket_report,
            "next_best_product": rec_report,
        },
    }

    report_dir.mkdir(parents=True, exist_ok=True)
    (report_dir / "uci_evaluation_report.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    return report


def main() -> None:
    parser = argparse.ArgumentParser(description="Run independent UCI Online Retail II ML benchmark.")
    parser.add_argument("--seed", type=int, default=42)
    args = parser.parse_args()
    rep = run_uci_benchmark(seed=args.seed)
    print(
        json.dumps(
            {
                "reorder_selected": rep["modules"]["reorder_30d"]["selected_model"],
                "inactivity_selected": rep["modules"]["inactivity_90d"]["selected_model"],
                "basket_rules": rep["modules"]["market_basket"]["rules_count"],
                "rec_selected": rep["modules"]["next_best_product"]["selected_model"],
            },
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
