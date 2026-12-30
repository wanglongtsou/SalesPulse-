"""Phase 2 baseline analytics: RFM segmentation, median-interval reorders, initial actions.

Strictly point-in-time at the dataset ``reference_date`` and completely isolated
from ``sim_truth``. All calculations derive exclusively from completed orders
and positive-quantity purchase events.
"""

from __future__ import annotations

import argparse
import json
from datetime import date, timedelta
from decimal import Decimal
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
import yaml
from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from database.models import (
    Customer,
    CustomerSegment,
    DatasetVersion,
    DataSource,
    ModelEvaluation,
    ModelVersion,
    OrderLineItem,
    Product,
    ReorderPrediction,
    RepAssignment,
    SalesAction,
    SalesOrder,
)
from database.session import get_session_factory


def _classify_frequency(median_gap: float | None, cv: float | None, cfg: dict[str, Any]) -> str:
    if median_gap is None or np.isnan(median_gap):
        return "One-time"
    fc = cfg["frequency_classification"]
    if cv is not None and not np.isnan(cv) and cv >= float(fc["irregular_cv_threshold"]):
        return "Irregular"
    if median_gap <= float(fc["monthly_max_median_days"]):
        return "Monthly"
    if median_gap <= float(fc["quarterly_max_median_days"]):
        return "Quarterly"
    if median_gap <= float(fc["semiannual_max_median_days"]):
        return "Semiannual"
    return "Annual"


def _classify_contact_status(
    event_count: int,
    days_since_last: int,
    median_gap: float | None,
    days_until: float | None,
    cycle_ratio: float | None,
    cfg: dict[str, Any],
) -> str:
    cs = cfg["contact_status"]
    if event_count < 2 or median_gap is None or days_until is None or cycle_ratio is None:
        return "Nurture"
    # Long-dormant relationships become Re-engage (cadence-aware so long cycles aren't false urgents)
    if cycle_ratio >= float(cs["reengage_min_cycle_ratio"]) and days_since_last >= int(
        cs["reengage_min_days_since"]
    ):
        return "Re-engage"
    if (
        float(cs["contact_now_min_days_until"])
        <= days_until
        <= float(cs["contact_now_max_days_until"])
        and cycle_ratio <= float(cs["contact_now_max_cycle_ratio"])
    ):
        return "Contact Now"
    if days_until < float(cs["contact_now_min_days_until"]):
        return "Re-engage"
    if days_until <= float(cs["contact_soon_max_days_until"]):
        return "Contact Soon"
    if days_until <= float(cs["upcoming_max_days_until"]):
        return "Upcoming"
    return "On Track"


def _assign_rfm_segment(r_q: int, f_q: int, m_q: int) -> str:
    if r_q >= 4 and f_q >= 4 and m_q >= 4:
        return "High-Value Recurring"
    if r_q >= 4 and f_q >= 3:
        return "Active Loyal"
    if r_q >= 4 and f_q <= 2:
        return "Recent Occasional"
    if r_q == 3 and m_q >= 4:
        return "High-Value Cooling"
    if r_q <= 2 and f_q >= 4:
        return "Previously Valuable Inactive"
    if r_q <= 2 and m_q >= 3:
        return "At-Risk Accounts"
    if r_q <= 2:
        return "Dormant Low-Volume"
    return "Steady Core"


def _priority_tier(score: float, scoring_cfg: dict[str, Any]) -> str:
    pt = scoring_cfg["priority_tiers"]
    if score >= float(pt["critical_min"]):
        return "Critical"
    if score >= float(pt["high_min"]):
        return "High"
    if score >= float(pt["medium_min"]):
        return "Medium"
    return "Low"


def _get_or_create_model_version(
    session: Session,
    dv_id: int,
    module_name: str,
    algorithm: str,
    version: str,
    ref_date: date,
    notes: str,
) -> ModelVersion:
    mv = session.scalar(
        select(ModelVersion).where(
            ModelVersion.dataset_version_id == dv_id,
            ModelVersion.module_name == module_name,
            ModelVersion.version == version,
        )
    )
    if mv is None:
        mv = ModelVersion(
            dataset_version_id=dv_id,
            module_name=module_name,
            algorithm=algorithm,
            version=version,
            is_baseline=True,
            is_selected=True,
            reference_date=ref_date,
            notes=notes,
        )
        session.add(mv)
        session.flush()
    return mv


def run_baseline_analytics(
    database_url: str | None = None,
    dataset_code: str | None = None,
    thresholds_path: Path = Path("config/thresholds.yaml"),
    scoring_path: Path = Path("config/scoring.yaml"),
) -> dict[str, int]:
    """Compute and persist baseline RFM segments, reorder rules, and initial actions."""
    t_cfg = yaml.safe_load(thresholds_path.read_text(encoding="utf-8"))
    s_cfg = yaml.safe_load(scoring_path.read_text(encoding="utf-8"))
    weights = s_cfg["weights"]

    session_factory = get_session_factory(database_url)
    with session_factory() as session:
        ds_query = select(DataSource).where(DataSource.source_type == "synthetic")
        if dataset_code:
            ds_query = ds_query.where(DataSource.code == dataset_code)
        ds = session.scalars(ds_query.order_by(DataSource.id)).first()
        if ds is None:
            raise RuntimeError("No synthetic DataSource found. Run ETL loader first.")

        dv = session.scalars(
            select(DatasetVersion)
            .where(DatasetVersion.data_source_id == ds.id)
            .order_by(DatasetVersion.id.desc())
        ).first()
        if dv is None:
            raise RuntimeError("No DatasetVersion found for synthetic DataSource.")

        ref_date = dv.reference_date

        # Load completed orders + rep assignments + positive line items
        cust_rows = session.execute(
            select(Customer.id, Customer.customer_code, RepAssignment.sales_rep_id)
            .join(RepAssignment, RepAssignment.customer_id == Customer.id)
            .where(Customer.dataset_version_id == dv.id, RepAssignment.is_active.is_(True))
        ).all()
        cust_df = pd.DataFrame(cust_rows, columns=["customer_id", "customer_code", "sales_rep_id"])

        order_rows = session.execute(
            select(
                SalesOrder.id,
                SalesOrder.customer_id,
                SalesOrder.order_date,
                SalesOrder.net_sales,
            ).where(
                SalesOrder.dataset_version_id == dv.id,
                SalesOrder.is_cancellation.is_(False),
                SalesOrder.order_date <= ref_date,
            )
        ).all()
        orders_df = pd.DataFrame(
            order_rows, columns=["sales_order_id", "customer_id", "order_date", "net_sales"]
        )
        orders_df["net_sales"] = orders_df["net_sales"].astype(float)

        line_rows = session.execute(
            select(
                OrderLineItem.customer_id,
                OrderLineItem.product_id,
                SalesOrder.order_date,
                OrderLineItem.quantity,
                OrderLineItem.net_sales,
                Product.name,
            )
            .join(SalesOrder, SalesOrder.id == OrderLineItem.sales_order_id)
            .join(Product, Product.id == OrderLineItem.product_id)
            .where(
                OrderLineItem.dataset_version_id == dv.id,
                SalesOrder.is_cancellation.is_(False),
                SalesOrder.order_date <= ref_date,
                OrderLineItem.is_return.is_(False),
                OrderLineItem.quantity > 0,
            )
        ).all()
        lines_df = pd.DataFrame(
            line_rows,
            columns=[
                "customer_id",
                "product_id",
                "order_date",
                "quantity",
                "net_sales",
                "product_name",
            ],
        )
        lines_df["net_sales"] = lines_df["net_sales"].astype(float)

        # ---- 1. RFM Segmentation Baseline ----
        rfm_mv = _get_or_create_model_version(
            session,
            dv.id,
            "segmentation",
            "RFM Quantile Rules",
            "rfm-v1.0",
            ref_date,
            "Transparent rule-based RFM quintile segmentation baseline.",
        )

        ord_agg = (
            orders_df.groupby("customer_id", as_index=False)
            .agg(
                last_order_date=("order_date", "max"),
                frequency_events=("sales_order_id", "nunique"),
                monetary_value=("net_sales", "sum"),
            )
        )
        rfm = cust_df.merge(ord_agg, on="customer_id", how="left")
        rfm["frequency_events"] = rfm["frequency_events"].fillna(0).astype(int)
        rfm["monetary_value"] = rfm["monetary_value"].fillna(0.0)
        rfm["recency_days"] = rfm["last_order_date"].apply(
            lambda d: (ref_date - d).days if pd.notna(d) else 999
        )

        def _quintile(series: pd.Series, ascending: bool = True) -> pd.Series:
            ranked = series.rank(method="first", ascending=ascending)
            return pd.qcut(ranked, q=min(5, len(series)), labels=False).fillna(0).astype(int) + 1

        rfm["r_q"] = _quintile(rfm["recency_days"], ascending=False)
        rfm["f_q"] = _quintile(rfm["frequency_events"], ascending=True)
        rfm["m_q"] = _quintile(rfm["monetary_value"], ascending=True)
        rfm["rfm_score"] = (
            rfm["r_q"].astype(str) + rfm["f_q"].astype(str) + rfm["m_q"].astype(str)
        )
        rfm["segment_label"] = [
            _assign_rfm_segment(int(r), int(f), int(m))
            for r, f, m in zip(rfm["r_q"], rfm["f_q"], rfm["m_q"], strict=True)
        ]

        # Clear previous snapshot for idempotency
        session.execute(
            delete(CustomerSegment).where(
                CustomerSegment.dataset_version_id == dv.id,
                CustomerSegment.reference_date == ref_date,
            )
        )
        seg_objs = [
            {
                "dataset_version_id": dv.id,
                "model_version_id": rfm_mv.id,
                "customer_id": int(row["customer_id"]),
                "reference_date": ref_date,
                "segment_label": row["segment_label"],
                "recency_days": int(row["recency_days"]),
                "frequency_events": int(row["frequency_events"]),
                "monetary_value": Decimal(f"{float(row['monetary_value']):.2f}"),
                "rfm_score": row["rfm_score"],
                "explanation": (
                    f"Last order {int(row['recency_days'])} days ago, "
                    f"{int(row['frequency_events'])} completed orders, "
                    f"${float(row['monetary_value']):,.2f} net sales (RFM {row['rfm_score']})."
                ),
            }
            for row in rfm.to_dict("records")
        ]
        session.bulk_insert_mappings(CustomerSegment.__mapper__, seg_objs)

        # ---- 2. Reorder Intelligence Baseline (Customer x Product Median Interval) ----
        reord_mv = _get_or_create_model_version(
            session,
            dv.id,
            "reorder",
            "Median Interpurchase Interval Rule",
            "reorder-baseline-v1.0",
            ref_date,
            "Customer-product median historical interpurchase interval with cadence-aware contact rules.",
        )

        # Aggregate same-day purchase events per (customer_id, product_id, order_date)
        events = (
            lines_df.groupby(
                ["customer_id", "product_id", "product_name", "order_date"], as_index=False
            )
            .agg(net_sales=("net_sales", "sum"), quantity=("quantity", "sum"))
            .sort_values(["customer_id", "product_id", "order_date"])
        )

        rep_lookup = dict(zip(cust_df["customer_id"], cust_df["sales_rep_id"], strict=True))

        session.execute(
            delete(ReorderPrediction).where(
                ReorderPrediction.dataset_version_id == dv.id,
                ReorderPrediction.reference_date == ref_date,
            )
        )
        session.execute(
            delete(SalesAction).where(
                SalesAction.dataset_version_id == dv.id,
                SalesAction.reference_date == ref_date,
            )
        )

        reorder_objs: list[dict[str, Any]] = []
        action_candidates: list[dict[str, Any]] = []
        action_seq = 1

        # Compute max sales for value normalization
        cp_totals = events.groupby(["customer_id", "product_id"], as_index=False)["net_sales"].sum()
        p95_val = float(np.percentile(cp_totals["net_sales"], 95)) if len(cp_totals) else 1.0
        p95_val = max(p95_val, 1.0)

        for (cid, pid), grp in events.groupby(["customer_id", "product_id"], sort=False):
            dates_list = list(grp["order_date"])
            ev_count = len(dates_list)
            last_dt: date = dates_list[-1]
            days_since = (ref_date - last_dt).days
            prod_name = str(grp["product_name"].iloc[0])
            lifetime_sales = float(grp["net_sales"].sum())

            if ev_count >= 2:
                gaps = np.diff([d.toordinal() for d in dates_list]).astype(float)
                med_gap = float(np.median(gaps))
                mean_gap = float(np.mean(gaps))
                cv = float(np.std(gaps) / mean_gap) if mean_gap > 0 else 0.0
                expected_dt = last_dt + timedelta(days=int(round(med_gap)))
                days_until = float((expected_dt - ref_date).days)
                cycle_ratio = float(days_since / max(1.0, med_gap))
            else:
                med_gap = None
                cv = None
                expected_dt = None
                days_until = None
                cycle_ratio = None

            freq_class = _classify_frequency(med_gap, cv, t_cfg)
            contact_status = _classify_contact_status(
                ev_count, days_since, med_gap, days_until, cycle_ratio, t_cfg
            )

            if med_gap is not None and days_until is not None:
                if days_until < 0:
                    expl = (
                        f"Typically reordered every {med_gap:.0f} days ({ev_count} events). "
                        f"Last purchase was {days_since} days ago ({abs(days_until):.0f} days past typical cycle)."
                    )
                else:
                    expl = (
                        f"Typically reordered every {med_gap:.0f} days ({ev_count} events). "
                        f"Last purchase was {days_since} days ago (next expected in ~{days_until:.0f} days)."
                    )
            else:
                expl = (
                    f"Single purchase recorded {days_since} days ago. "
                    f"Insufficient history to estimate a reliable reorder interval."
                )

            reorder_objs.append(
                {
                    "dataset_version_id": dv.id,
                    "model_version_id": reord_mv.id,
                    "customer_id": int(cid),
                    "product_id": int(pid),
                    "reference_date": ref_date,
                    "last_purchase_date": last_dt,
                    "event_count": ev_count,
                    "days_since_last": days_since,
                    "median_interval_days": round(med_gap, 1) if med_gap is not None else None,
                    "predicted_interval_days": round(med_gap, 1) if med_gap is not None else None,
                    "expected_reorder_date": expected_dt,
                    "days_until_reorder": round(days_until, 1) if days_until is not None else None,
                    "cycle_progress": round(cycle_ratio, 3) if cycle_ratio is not None else None,
                    "reorder_prob_30d": None,  # Populated in Phase 3 by calibrated ML models
                    "interval_lower_days": None,
                    "interval_upper_days": None,
                    "frequency_class": freq_class,
                    "contact_status": contact_status,
                    "explanation": expl,
                    "evidence_json": {
                        "method": "median_interpurchase_interval_baseline",
                        "cv": round(cv, 3) if cv is not None else None,
                        "lifetime_net_sales": round(lifetime_sales, 2),
                    },
                }
            )

            if contact_status in {"Contact Now", "Contact Soon", "Re-engage"}:
                urgency_norm = (
                    0.95
                    if contact_status == "Contact Now"
                    else 0.72
                    if contact_status == "Re-engage"
                    else 0.58
                )
                val_norm = min(1.0, lifetime_sales / p95_val)
                rel_norm = min(1.0, ev_count / 12.0) * (1.0 - min(0.5, (cv or 0.3) * 0.5))
                rel_norm = max(0.2, rel_norm)
                relationship_norm = min(1.0, ev_count / 10.0)
                score = 100.0 * (
                    float(weights["urgency"]) * urgency_norm
                    + float(weights["business_value"]) * val_norm
                    + float(weights["prediction_reliability"]) * rel_norm
                    + float(weights["relationship_relevance"]) * relationship_norm
                )
                score = round(score, 1)
                tier = _priority_tier(score, s_cfg)

                cat_label = (
                    "Overdue Replenishment"
                    if contact_status == "Contact Now" and (days_until or 0) < 0
                    else "Upcoming Replenishment"
                    if contact_status in {"Contact Now", "Contact Soon"}
                    else "Re-engagement"
                )
                rec_text = (
                    f"Follow up on {prod_name} replenishment"
                    if contact_status != "Re-engage"
                    else f"Re-engage dormant relationship for {prod_name}"
                )
                action_candidates.append(
                    {
                        "action_code": f"ACT-{action_seq:06d}",
                        "dataset_version_id": dv.id,
                        "sales_rep_id": int(rep_lookup[int(cid)]),
                        "customer_id": int(cid),
                        "product_id": int(pid),
                        "related_product_id": None,
                        "action_category": cat_label,
                        "contact_status": contact_status,
                        "recommended_action": rec_text,
                        "priority_score": score,
                        "priority_tier": tier,
                        "historical_net_sales": Decimal(f"{lifetime_sales:.2f}"),
                        "estimated_value": Decimal(f"{(lifetime_sales / max(1, ev_count)):.2f}"),
                        "reference_date": ref_date,
                        "model_version": reord_mv.version,
                        "status": "New",
                        "explanation": expl,
                        "evidence_json": {
                            "score_type": "business_heuristic_not_probability",
                            "components": {
                                "urgency": round(urgency_norm, 3),
                                "business_value": round(val_norm, 3),
                                "reliability": round(rel_norm, 3),
                                "relationship": round(relationship_norm, 3),
                            },
                            "event_count": ev_count,
                            "median_interval_days": round(med_gap, 1) if med_gap else None,
                            "days_since_last": days_since,
                        },
                    }
                )
                action_seq += 1

        for i in range(0, len(reorder_objs), 5000):
            session.bulk_insert_mappings(ReorderPrediction.__mapper__, reorder_objs[i : i + 5000])

        # Keep top 400 prioritized actions per rep to avoid noise overload in workspace
        action_candidates.sort(key=lambda x: x["priority_score"], reverse=True)
        per_rep_counts: dict[int, int] = {}
        kept_actions: list[dict[str, Any]] = []
        for act in action_candidates:
            rid = int(act["sales_rep_id"])
            if per_rep_counts.get(rid, 0) < 400:
                kept_actions.append(act)
                per_rep_counts[rid] = per_rep_counts.get(rid, 0) + 1

        if kept_actions:
            session.bulk_insert_mappings(SalesAction.__mapper__, kept_actions)

        # Log simple summary metadata in model_evaluations
        session.add(
            ModelEvaluation(
                model_version_id=rfm_mv.id,
                split_name="snapshot",
                sample_size=len(seg_objs),
                metrics_json={
                    "segments": pd.Series([s["segment_label"] for s in seg_objs])
                    .value_counts()
                    .to_dict()
                },
                limitations="Rule-based RFM quintiles; unsupervised K-Means benchmark added in Phase 3.",
            )
        )
        session.add(
            ModelEvaluation(
                model_version_id=reord_mv.id,
                split_name="snapshot",
                sample_size=len(reorder_objs),
                metrics_json={
                    "contact_status_counts": pd.Series([r["contact_status"] for r in reorder_objs])
                    .value_counts()
                    .to_dict()
                },
                limitations="Heuristic baseline without calibrated probability; ML benchmark added in Phase 3.",
            )
        )
        session.commit()

    return {
        "customer_segments": len(seg_objs),
        "reorder_predictions": len(reorder_objs),
        "sales_actions": len(kept_actions),
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Run Phase 2 baseline analytics.")
    parser.add_argument("--database-url", type=str, default=None)
    parser.add_argument("--dataset-code", type=str, default=None)
    args = parser.parse_args()
    result = run_baseline_analytics(args.database_url, args.dataset_code)
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
