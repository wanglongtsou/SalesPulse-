"""Unit tests verifying zero temporal leakage and recommendation filtering."""

from __future__ import annotations

from datetime import date

import pandas as pd
import pytest

from ml.recommendations.train import build_and_evaluate_recommendations
from pipelines.feature_engineering.features import (
    build_customer_features,
    build_customer_product_features,
)


def _sample_orders_lines() -> tuple[pd.DataFrame, pd.DataFrame]:
    orders = pd.DataFrame(
        [
            {"sales_order_id": 1, "customer_id": 10, "order_date": date(2025, 1, 10), "net_sales": 100.0, "is_cancellation": False},
            {"sales_order_id": 2, "customer_id": 10, "order_date": date(2025, 2, 10), "net_sales": 150.0, "is_cancellation": False},
            {"sales_order_id": 3, "customer_id": 10, "order_date": date(2025, 4, 15), "net_sales": 9999.0, "is_cancellation": False},  # future!
            {"sales_order_id": 4, "customer_id": 20, "order_date": date(2025, 1, 15), "net_sales": 200.0, "is_cancellation": False},
            {"sales_order_id": 5, "customer_id": 20, "order_date": date(2025, 2, 20), "net_sales": 220.0, "is_cancellation": False},
        ]
    )
    lines = pd.DataFrame(
        [
            {"sales_order_id": 1, "customer_id": 10, "product_id": 101, "category_id": 1, "order_date": date(2025, 1, 10), "quantity": 2, "net_sales": 100.0, "is_return": False},
            {"sales_order_id": 2, "customer_id": 10, "product_id": 101, "category_id": 1, "order_date": date(2025, 2, 10), "quantity": 3, "net_sales": 150.0, "is_return": False},
            {"sales_order_id": 3, "customer_id": 10, "product_id": 101, "category_id": 1, "order_date": date(2025, 4, 15), "quantity": 99, "net_sales": 9999.0, "is_return": False},  # future!
            {"sales_order_id": 4, "customer_id": 20, "product_id": 101, "category_id": 1, "order_date": date(2025, 1, 15), "quantity": 1, "net_sales": 100.0, "is_return": False},
            {"sales_order_id": 4, "customer_id": 20, "product_id": 102, "category_id": 2, "order_date": date(2025, 1, 15), "quantity": 1, "net_sales": 100.0, "is_return": False},
            {"sales_order_id": 5, "customer_id": 20, "product_id": 103, "category_id": 2, "order_date": date(2025, 2, 20), "quantity": 2, "net_sales": 220.0, "is_return": False},
        ]
    )
    return orders, lines


@pytest.mark.unit
def test_no_temporal_leakage_in_features() -> None:
    ref = date(2025, 3, 1)
    orders, lines = _sample_orders_lines()

    f_with_future = build_customer_features(orders, lines, ref)
    f_no_future = build_customer_features(
        orders.loc[orders["order_date"] <= ref],
        lines.loc[lines["order_date"] <= ref],
        ref,
    )
    pd.testing.assert_frame_equal(f_with_future, f_no_future)

    cp_with_future = build_customer_product_features(lines, ref, min_events=2)
    cp_no_future = build_customer_product_features(lines.loc[lines["order_date"] <= ref], ref, min_events=2)
    pd.testing.assert_frame_equal(cp_with_future, cp_no_future)


@pytest.mark.unit
def test_recommendations_exclude_already_purchased_items() -> None:
    _, lines = _sample_orders_lines()
    recs, _ = build_and_evaluate_recommendations(
        lines, ref_date=date(2025, 3, 1), eval_ref_date=date(2025, 2, 1), top_k=5, horizon_days=30
    )
    c10_recs = set(recs.loc[recs["customer_id"] == 10, "recommended_product_id"].tolist())
    assert 101 not in c10_recs
