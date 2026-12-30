"""Integration tests for idempotent ETL loading using a temporary SQLite database."""

from __future__ import annotations

from pathlib import Path

import pytest
from sqlalchemy import func, select

from database.models import Customer, OrderLineItem, RepAssignment, SalesOrder, SalesRep
from database.session import get_session_factory
from pipelines.generation.synthetic_generator import generate_synthetic_dataset
from pipelines.transformation.load_synthetic import load_synthetic_to_db


@pytest.mark.integration
def test_etl_load_is_idempotent(tmp_path: Path) -> None:
    cfg = Path("config/synthetic.yaml")
    data_dir = tmp_path / "ci_data"
    db_path = tmp_path / "test_salespulse.sqlite"
    db_url = f"sqlite:///{db_path.as_posix()}"

    manifest = generate_synthetic_dataset(cfg, data_dir, seed=77, ci_fixture=True)

    first = load_synthetic_to_db(data_dir, cfg, database_url=db_url, is_ci_fixture=True)
    second = load_synthetic_to_db(data_dir, cfg, database_url=db_url, is_ci_fixture=True)

    assert first["customers_inserted"] == manifest["row_counts"]["customers"]
    assert first["orders_inserted"] == manifest["row_counts"]["sales_orders"]
    assert first["lines_inserted"] == manifest["row_counts"]["order_line_items"]

    # Second run inserts zero duplicates
    assert second["customers_inserted"] == 0
    assert second["orders_inserted"] == 0
    assert second["lines_inserted"] == 0

    with get_session_factory(db_url)() as session:
        assert session.scalar(select(func.count(SalesRep.id))) == 4
        assert session.scalar(select(func.count(Customer.id))) == manifest["row_counts"]["customers"]
        assert session.scalar(select(func.count(RepAssignment.id))) == manifest["row_counts"]["customers"]
        assert session.scalar(select(func.count(SalesOrder.id))) == manifest["row_counts"]["sales_orders"]
        assert session.scalar(select(func.count(OrderLineItem.id))) == manifest["row_counts"]["order_line_items"]
