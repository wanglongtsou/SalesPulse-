"""End-to-end Phase 3 ML training, chronological evaluation, and persistence pipeline."""

from __future__ import annotations

import argparse
import json
from datetime import date, timedelta
from pathlib import Path
from typing import Any

import pandas as pd
from sqlalchemy import delete, select

from database.models import (
    AnomalyAlert,
    AssociationRule,
    DatasetVersion,
    DataSource,
    InactivityPrediction,
    ModelEvaluation,
    ModelVersion,
    OrderLineItem,
    Product,
    ProductRecommendation,
    ReorderPrediction,
    SalesOrder,
)
from database.session import get_session_factory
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


def _format_markdown_report(report: dict[str, Any]) -> str:
    lines = [
        "# SalesPulse — Synthetic Model Evaluation Report (Phase 3)",
        "",
        f"- **Dataset:** `{report['dataset_code']}` v`{report['dataset_version']}` (USD)",
        f"- **Reference Date (Live Scoring):** `{report['reference_date']}`",
        f"- **Train Snapshots:** {', '.join(report['train_snapshots'])}",
        f"- **Untouched Test Snapshot:** `{report['test_snapshot']}`",
        "",
        "> **Disclosure:** Metrics below are computed on *synthetic* data with controlled behavioral",
        "> patterns and must not be represented as real-world life sciences commercial performance.",
        "",
    ]

    r_rep = report["modules"]["reorder_30d"]
    lines += [
        "## Module 2 — Reorder Prediction (30-Day Horizon)",
        f"- Selected model: **`{r_rep['selected_model']}`** (train n={r_rep['train_size']}, test n={r_rep['test_size']}, positive rate={r_rep['test_positive_rate']})",
        "",
        "| Model | ROC-AUC | PR-AUC | Brier Score |",
        "| --- | ---: | ---: | ---: |",
    ]
    for name, m in r_rep["models"].items():
        lines.append(f"| `{name}` | {m['roc_auc']:.4f} | {m['pr_auc']:.4f} | {m['brier_score']:.4f} |")
    lines += [
        "",
        f"Conditional timing baseline MAE: **{r_rep['conditional_timing']['baseline_mae_days']} days** "
        f"(Median AE: **{r_rep['conditional_timing']['baseline_median_ae_days']} days**, n={r_rep['conditional_timing']['sample_size_reordered']}).",
        "",
    ]

    i_rep = report["modules"]["inactivity_90d"]
    lines += [
        "## Module 4 — Customer Inactivity Risk (90-Day Horizon)",
        f"- Selected model: **`{i_rep['selected_model']}`** (train n={i_rep['train_size']}, test n={i_rep['test_size']}, positive rate={i_rep['test_positive_rate']})",
        "",
        "| Model | ROC-AUC | PR-AUC | Brier Score | F1@0.5 |",
        "| --- | ---: | ---: | ---: | ---: |",
    ]
    for name, m in i_rep["models"].items():
        lines.append(f"| `{name}` | {m['roc_auc']:.4f} | {m['pr_auc']:.4f} | {m['brier_score']:.4f} | {m['f1_at_0_5']:.4f} |")
    lines.append("")

    seg = report["modules"]["segmentation"]
    lines += [
        "## Module 1 — Customer Segmentation (K-Means vs. RFM Baseline)",
        f"- Selected `k={seg['selected_k']}` | Silhouette: **{seg['best_silhouette']}** | Stability ARI: **{seg['stability_ari']}**",
        "",
    ]

    anom = report["modules"]["anomaly"]
    lines += [
        "## Module 3 — Frequency & Anomaly Intelligence",
        f"- Evaluated accounts: **{anom['customers_evaluated']}** | Total alerts: **{anom['alerts_total']}** "
        f"(positive: {anom['positive_alerts']}, negative: {anom['negative_alerts']})",
        "",
    ]

    mb = report["modules"]["market_basket"]
    lines += [
        "## Module 5 — Market Basket Analysis (FP-Growth)",
        f"- Total completed orders: **{mb['total_orders']}** | Rules retained: **{mb['rules_count']}** | Top lift: **{mb['top_lift']}**",
        "",
    ]

    rec = report["modules"]["next_best_product"]
    lines += [
        "## Module 6 — Next-Best-Product Recommendations",
        f"- Selected strategy: **`{rec['selected_model']}`** (evaluated on n={rec['eval_customers_with_new_purchases']} customers)",
        "",
        "| Strategy | Precision@5 | Recall@5 | NDCG@5 | HitRate@5 | Coverage |",
        "| --- | ---: | ---: | ---: | ---: | ---: |",
    ]
    for name, m in rec["models"].items():
        lines.append(
            f"| `{name}` | {m['precision_at_5']:.4f} | {m['recall_at_5']:.4f} | {m['ndcg_at_5']:.4f} | {m['hit_rate_at_5']:.4f} | {m['catalog_coverage']:.4f} |"
        )
    lines.append("")
    return "\n".join(lines)


def run_phase3_training(
    database_url: str | None = None,
    report_dir: Path = Path("reports/model_evaluation"),
    seed: int = 42,
) -> dict[str, Any]:
    session_factory = get_session_factory(database_url)
    with session_factory() as session:
        ds = session.scalars(
            select(DataSource).where(DataSource.source_type == "synthetic").order_by(DataSource.id)
        ).first()
        if ds is None:
            raise RuntimeError("No synthetic DataSource found.")
        dv = session.scalars(
            select(DatasetVersion)
            .where(DatasetVersion.data_source_id == ds.id)
            .order_by(DatasetVersion.id.desc())
        ).first()
        if dv is None:
            raise RuntimeError("No synthetic DatasetVersion found.")

        ref_date: date = dv.reference_date
        train_snapshots = [date(2025, 5, 31), date(2025, 8, 31), date(2025, 11, 30)]
        test_snapshot = date(2026, 8, 31)

        ord_rows = session.execute(
            select(
                SalesOrder.id,
                SalesOrder.customer_id,
                SalesOrder.order_date,
                SalesOrder.net_sales,
                SalesOrder.is_cancellation,
            ).where(SalesOrder.dataset_version_id == dv.id)
        ).all()
        orders_df = pd.DataFrame(
            ord_rows,
            columns=["sales_order_id", "customer_id", "order_date", "net_sales", "is_cancellation"],
        )
        orders_df["net_sales"] = orders_df["net_sales"].astype(float)

        line_rows = session.execute(
            select(
                OrderLineItem.sales_order_id,
                OrderLineItem.customer_id,
                OrderLineItem.product_id,
                Product.category_id,
                SalesOrder.order_date,
                OrderLineItem.quantity,
                OrderLineItem.net_sales,
                OrderLineItem.is_return,
            )
            .join(SalesOrder, SalesOrder.id == OrderLineItem.sales_order_id)
            .join(Product, Product.id == OrderLineItem.product_id)
            .where(
                OrderLineItem.dataset_version_id == dv.id,
                SalesOrder.is_cancellation.is_(False),
            )
        ).all()
        lines_df = pd.DataFrame(
            line_rows,
            columns=[
                "sales_order_id",
                "customer_id",
                "product_id",
                "category_id",
                "order_date",
                "quantity",
                "net_sales",
                "is_return",
            ],
        )
        lines_df["net_sales"] = lines_df["net_sales"].astype(float)

        # ---- Build point-in-time datasets (ZERO sim_truth access) ----
        live_cust_feat = build_customer_features(orders_df, lines_df, ref_date)
        live_cp_feat = build_customer_product_features(lines_df, ref_date, min_events=2)

        # Module 1: Segmentation (K-Means benchmark)
        _, seg_metrics = fit_and_evaluate_segmentation(live_cust_feat, seed=seed)

        # Module 2: Reorder 30-day
        r_train_parts = []
        for snap in train_snapshots:
            cp = build_customer_product_features(lines_df, snap, min_events=2)
            lbl = build_reorder_labels(lines_df, snap, horizon_days=30)
            m = cp.merge(lbl, on=["customer_id", "product_id"], how="left")
            m["reordered_in_horizon"] = m["reordered_in_horizon"].fillna(0).astype(int)
            r_train_parts.append(m)
        r_train = pd.concat(r_train_parts, ignore_index=True)

        cp_test = build_customer_product_features(lines_df, test_snapshot, min_events=2)
        lbl_test = build_reorder_labels(lines_df, test_snapshot, horizon_days=30)
        r_test = cp_test.merge(lbl_test, on=["customer_id", "product_id"], how="left")
        r_test["reordered_in_horizon"] = r_test["reordered_in_horizon"].fillna(0).astype(int)

        reorder_probs, reorder_best, reorder_report = train_and_evaluate_reorder(
            r_train, r_test, live_cp_feat, seed=seed
        )

        # Module 3: Anomalies
        alerts_df, anomaly_report = detect_anomalies(live_cust_feat, seed=seed)

        # Module 4: Inactivity 90-day (eligible: >=2 orders and active within trailing 365d)
        i_train_parts = []
        for snap in train_snapshots:
            cf = build_customer_features(orders_df, lines_df, snap)
            cf = cf.loc[(cf["total_orders"] >= 2) & (cf["recency_days"] <= 365)].copy()
            fut = build_inactivity_labels(orders_df, snap, horizon_days=90)
            m = cf.merge(fut, on="customer_id", how="left")
            m["inactive_90d"] = (m["had_future_order"].fillna(0) == 0).astype(int)
            i_train_parts.append(m)
        i_train = pd.concat(i_train_parts, ignore_index=True)

        cf_test = build_customer_features(orders_df, lines_df, test_snapshot)
        cf_test = cf_test.loc[(cf_test["total_orders"] >= 2) & (cf_test["recency_days"] <= 365)].copy()
        fut_test = build_inactivity_labels(orders_df, test_snapshot, horizon_days=90)
        i_test = cf_test.merge(fut_test, on="customer_id", how="left")
        i_test["inactive_90d"] = (i_test["had_future_order"].fillna(0) == 0).astype(int)

        live_elig = live_cust_feat.loc[
            (live_cust_feat["total_orders"] >= 2) & (live_cust_feat["recency_days"] <= 365)
        ].copy()
        inact_scored, inact_best, inact_report = train_and_evaluate_inactivity(
            i_train, i_test, live_elig, seed=seed
        )

        # Module 5: Market Basket
        rules_df, basket_report = mine_association_rules(lines_df, ref_date)

        # Module 6: Next-Best-Product Recommendations (eval at ref_date - 90d = test_snapshot)
        recs_df, rec_report = build_and_evaluate_recommendations(
            lines_df, ref_date=ref_date, eval_ref_date=test_snapshot, top_k=5, horizon_days=90
        )

        # ---- Persist Model Versions & Predictions ----
        def _register(mod: str, algo: str, ver: str, metrics: dict[str, Any], lim: str) -> ModelVersion:
            mv = session.scalar(
                select(ModelVersion).where(
                    ModelVersion.dataset_version_id == dv.id,
                    ModelVersion.module_name == mod,
                    ModelVersion.version == ver,
                )
            )
            if mv is None:
                mv = ModelVersion(
                    dataset_version_id=dv.id,
                    module_name=mod,
                    algorithm=algo,
                    version=ver,
                    is_baseline=False,
                    is_selected=True,
                    reference_date=ref_date,
                    train_period=f"{train_snapshots[0]}..{train_snapshots[-1]}",
                    test_period=str(test_snapshot),
                    notes=lim,
                )
                session.add(mv)
                session.flush()
            session.add(
                ModelEvaluation(
                    model_version_id=mv.id,
                    split_name="test",
                    sample_size=int(metrics.get("test_size", metrics.get("sample_size", 0))),
                    metrics_json=metrics,
                    limitations=lim,
                )
            )
            return mv

        mv_reord = _register(
            "reorder", reorder_best, "reorder-ml-v1.0", reorder_report, reorder_report["limitations"]
        )
        mv_inact = _register(
            "inactivity", inact_best, "inactivity-ml-v1.0", inact_report, inact_report["limitations"]
        )
        mv_anom = _register(
            "anomaly", "Robust Z + IsolationForest", "anomaly-v1.0", anomaly_report, anomaly_report["limitations"]
        )
        mv_basket = _register(
            "market_basket", "FP-Growth", "basket-v1.0", basket_report, basket_report.get("limitations", "")
        )
        mv_rec = _register(
            "recommendations", rec_report["selected_model"], "recs-v1.0", rec_report, rec_report["limitations"]
        )
        _register("segmentation", "K-Means", "kmeans-v1.0", seg_metrics, seg_metrics["limitations"])

        # Update reorder_prob_30d on existing ReorderPrediction rows
        prob_map = dict(
            zip(
                zip(live_cp_feat["customer_id"].astype(int), live_cp_feat["product_id"].astype(int), strict=True),
                reorder_probs.astype(float),
                strict=True,
            )
        )
        existing_reorders = session.scalars(
            select(ReorderPrediction).where(
                ReorderPrediction.dataset_version_id == dv.id,
                ReorderPrediction.reference_date == ref_date,
            )
        ).all()
        for rp in existing_reorders:
            p = prob_map.get((rp.customer_id, rp.product_id))
            if p is not None:
                rp.reorder_prob_30d = round(p, 4)
                rp.model_version_id = mv_reord.id

        # Replace InactivityPredictions
        session.execute(
            delete(InactivityPrediction).where(
                InactivityPrediction.dataset_version_id == dv.id,
                InactivityPrediction.reference_date == ref_date,
            )
        )
        if not inact_scored.empty:
            inact_objs = [
                {
                    "dataset_version_id": dv.id,
                    "model_version_id": mv_inact.id,
                    "customer_id": int(r["customer_id"]),
                    "reference_date": ref_date,
                    "horizon_days": 90,
                    "inactivity_prob": float(r["inactivity_prob"]),
                    "risk_tier": r["risk_tier"],
                    "explanation": r["explanation"],
                    "shap_json": r["shap_json"],
                }
                for r in inact_scored.to_dict("records")
            ]
            session.bulk_insert_mappings(InactivityPrediction.__mapper__, inact_objs)

        # Replace AnomalyAlerts
        session.execute(
            delete(AnomalyAlert).where(
                AnomalyAlert.dataset_version_id == dv.id,
                AnomalyAlert.reference_date == ref_date,
            )
        )
        if not alerts_df.empty:
            anom_objs = [
                {
                    "dataset_version_id": dv.id,
                    "model_version_id": mv_anom.id,
                    "customer_id": int(r["customer_id"]),
                    "product_id": None,
                    "reference_date": ref_date,
                    "anomaly_type": r["anomaly_type"],
                    "direction": r["direction"],
                    "severity": r["severity"],
                    "observed_value": float(r["observed_value"]),
                    "expected_value": float(r["expected_value"]),
                    "deviation_score": float(r["deviation_score"]),
                    "explanation": r["explanation"],
                    "evidence_json": r["evidence_json"],
                }
                for r in alerts_df.to_dict("records")
            ]
            session.bulk_insert_mappings(AnomalyAlert.__mapper__, anom_objs)

        # Replace AssociationRules
        session.execute(delete(AssociationRule).where(AssociationRule.dataset_version_id == dv.id))
        if not rules_df.empty:
            rule_objs = [
                {
                    "dataset_version_id": dv.id,
                    "model_version_id": mv_basket.id,
                    "industry_id": None,
                    "antecedent_product_id": int(r["antecedent_product_id"]),
                    "consequent_product_id": int(r["consequent_product_id"]),
                    "support": round(float(r["support"]), 5),
                    "confidence": round(float(r["confidence"]), 5),
                    "lift": round(float(r["lift"]), 4),
                    "support_count": int(r["support_count"]),
                    "stability_score": None,
                }
                for r in rules_df.to_dict("records")
            ]
            session.bulk_insert_mappings(AssociationRule.__mapper__, rule_objs)

        # Replace ProductRecommendations
        session.execute(delete(ProductRecommendation).where(ProductRecommendation.dataset_version_id == dv.id))
        if not recs_df.empty:
            rec_objs = [
                {
                    "dataset_version_id": dv.id,
                    "model_version_id": mv_rec.id,
                    "customer_id": int(r["customer_id"]),
                    "originating_product_id": int(r["originating_product_id"])
                    if pd.notna(r["originating_product_id"])
                    else None,
                    "recommended_product_id": int(r["recommended_product_id"]),
                    "rec_type": r["rec_type"],
                    "rank": int(r["rank"]),
                    "score": float(r["score"]),
                    "score_type": r["score_type"],
                    "explanation": r["explanation"],
                    "evidence_json": None,
                }
                for r in recs_df.to_dict("records")
            ]
            for start in range(0, len(rec_objs), 5000):
                session.bulk_insert_mappings(ProductRecommendation.__mapper__, rec_objs[start : start + 5000])

        session.commit()

        full_report: dict[str, Any] = {
            "dataset_code": ds.code,
            "dataset_version": dv.version,
            "reference_date": ref_date.isoformat(),
            "train_snapshots": [d.isoformat() for d in train_snapshots],
            "test_snapshot": test_snapshot.isoformat(),
            "modules": {
                "segmentation": seg_metrics,
                "reorder_30d": reorder_report,
                "anomaly": anomaly_report,
                "inactivity_90d": inact_report,
                "market_basket": basket_report,
                "next_best_product": rec_report,
            },
        }

        report_dir.mkdir(parents=True, exist_ok=True)
        (report_dir / "synthetic_evaluation_report.json").write_text(
            json.dumps(full_report, indent=2), encoding="utf-8"
        )
        (report_dir / "synthetic_evaluation_report.md").write_text(
            _format_markdown_report(full_report), encoding="utf-8"
        )

    _ = timedelta
    return full_report


def main() -> None:
    parser = argparse.ArgumentParser(description="Run Phase 3 ML training & evaluation pipeline.")
    parser.add_argument("--database-url", type=str, default=None)
    parser.add_argument("--seed", type=int, default=42)
    args = parser.parse_args()
    report = run_phase3_training(database_url=args.database_url, seed=args.seed)
    print(
        json.dumps(
            {
                "reorder_selected": report["modules"]["reorder_30d"]["selected_model"],
                "inactivity_selected": report["modules"]["inactivity_90d"]["selected_model"],
                "segmentation_k": report["modules"]["segmentation"]["selected_k"],
                "anomaly_alerts": report["modules"]["anomaly"]["alerts_total"],
                "basket_rules": report["modules"]["market_basket"]["rules_count"],
                "rec_selected": report["modules"]["next_best_product"]["selected_model"],
            },
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
