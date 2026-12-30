"""Idempotent ETL loader for synthetic life sciences datasets into PostgreSQL/SQLite.

Loads reference entities, customers, rep assignments, products, sales orders,
order line items, and (separately into schema ``sim_truth`` on PostgreSQL)
restricted simulation ground truth.
"""

from __future__ import annotations

import argparse
import json
from datetime import UTC, date, datetime
from decimal import Decimal
from pathlib import Path

import pandas as pd
import yaml
from sqlalchemy import select
from sqlalchemy.orm import Session

from database.models import (
    Base,
    Customer,
    DataQualityCheck,
    DatasetVersion,
    DataSource,
    Industry,
    IngestionRun,
    OrderLineItem,
    Product,
    ProductCategory,
    Region,
    RepAssignment,
    Role,
    SalesOrder,
    SalesRep,
    SimTruthBase,
    SimulationGroundTruth,
)
from database.session import get_engine, get_session_factory
from pipelines.validation.synthetic_validator import validate_synthetic_dataset


def _ensure_roles(session: Session) -> None:
    defaults = [("admin", "Administrator"), ("sales_rep", "Sales Representative"), ("demo_visitor", "Public Demo Visitor")]
    existing = {r.code for r in session.scalars(select(Role)).all()}
    for code, name in defaults:
        if code not in existing:
            session.add(Role(code=code, name=name))
    session.flush()


def load_synthetic_to_db(
    data_dir: Path,
    config_path: Path = Path("config/synthetic.yaml"),
    database_url: str | None = None,
    is_ci_fixture: bool = False,
) -> dict[str, int]:
    """Load validated synthetic parquet artifacts idempotently into the target DB."""
    report = validate_synthetic_dataset(data_dir, config_path, is_ci_fixture=is_ci_fixture)
    if not report["all_passed"]:
        raise ValueError("Synthetic dataset failed validation; aborting ETL load.")

    cfg = yaml.safe_load(config_path.read_text(encoding="utf-8"))
    manifest = json.loads((data_dir / "manifest.json").read_text(encoding="utf-8"))

    engine = get_engine(database_url)
    Base.metadata.create_all(engine)
    if engine.dialect.name == "postgresql":
        with engine.begin() as conn:
            conn.exec_driver_sql("CREATE SCHEMA IF NOT EXISTS sim_truth")
        SimTruthBase.metadata.create_all(engine)

    session_factory = get_session_factory(database_url)
    loaded_counts: dict[str, int] = {}

    with session_factory() as session:
        _ensure_roles(session)

        # Data source
        ds_code = manifest["dataset_code"]
        ds = session.scalar(select(DataSource).where(DataSource.code == ds_code))
        if ds is None:
            ds = DataSource(
                code=ds_code,
                name="Synthetic Life Sciences B2B Sales",
                source_type="synthetic",
                currency=manifest["currency"],
                license_name="MIT (Synthetic Demo Data)",
                description=cfg["dataset"]["description"],
            )
            session.add(ds)
            session.flush()

        # Dataset version
        dv = session.scalar(
            select(DatasetVersion).where(
                DatasetVersion.data_source_id == ds.id,
                DatasetVersion.version == manifest["version"],
            )
        )
        if dv is None:
            dv = DatasetVersion(
                data_source_id=ds.id,
                version=manifest["version"],
                period_start=date.fromisoformat(manifest["period_start"]),
                period_end=date.fromisoformat(manifest["period_end"]),
                reference_date=date.fromisoformat(manifest["reference_date"]),
                row_count=int(manifest["row_counts"]["order_line_items"]),
                status="active",
                notes=f"seed={manifest['seed']}",
            )
            session.add(dv)
            session.flush()

        run = IngestionRun(
            dataset_version_id=dv.id,
            pipeline_name="load_synthetic_to_db",
            status="running",
            records_read=sum(manifest["row_counts"].values()),
        )
        session.add(run)
        session.flush()

        # Record quality checks
        for chk in report["checks"]:
            session.add(
                DataQualityCheck(
                    ingestion_run_id=run.id,
                    dataset_version_id=dv.id,
                    check_name=chk["check_name"],
                    severity="error" if not chk["passed"] else "info",
                    passed=chk["passed"],
                    metric_value=chk["metric_value"],
                    details_json={"detail": chk.get("detail", "")},
                )
            )

        # Industries, Regions, Categories
        ind_map: dict[str, int] = {i.code: i.id for i in session.scalars(select(Industry)).all()}
        for ind in cfg["industries"]:
            if ind["code"] not in ind_map:
                ind_obj = Industry(code=ind["code"], name=ind["name"])
                session.add(ind_obj)
                session.flush()
                ind_map[ind_obj.code] = ind_obj.id

        reg_map: dict[str, int] = {r.code: r.id for r in session.scalars(select(Region)).all()}
        for reg in cfg["regions"]:
            if reg["code"] not in reg_map:
                reg_obj = Region(code=reg["code"], name=reg["name"])
                session.add(reg_obj)
                session.flush()
                reg_map[reg_obj.code] = reg_obj.id

        cat_map: dict[str, int] = {c.code: c.id for c in session.scalars(select(ProductCategory)).all()}
        for cat in cfg["product_categories"]:
            if cat["code"] not in cat_map:
                cat_obj = ProductCategory(code=cat["code"], name=cat["name"])
                session.add(cat_obj)
                session.flush()
                cat_map[cat_obj.code] = cat_obj.id

        # Sales Representatives
        reps_df = pd.read_parquet(data_dir / "representatives.parquet")
        rep_map: dict[str, int] = {r.rep_code: r.id for r in session.scalars(select(SalesRep)).all()}
        for row in reps_df.to_dict("records"):
            if row["code"] not in rep_map:
                rep = SalesRep(
                    rep_code=row["code"],
                    full_name=row["name"],
                    email=row["email"],
                    specialization=row["specialization"],
                    bio=row["bio"],
                    is_active=True,
                )
                session.add(rep)
                session.flush()
                rep_map[rep.rep_code] = rep.id
        loaded_counts["representatives"] = len(rep_map)

        # Customers & Rep Assignments (idempotent)
        cust_df = pd.read_parquet(data_dir / "customers.parquet")
        existing_custs: dict[str, int] = {
            c.customer_code: c.id
            for c in session.scalars(
                select(Customer).where(Customer.dataset_version_id == dv.id)
            ).all()
        }
        new_custs = 0
        for row in cust_df.to_dict("records"):
            if row["customer_code"] in existing_custs:
                continue
            cust = Customer(
                dataset_version_id=dv.id,
                customer_code=row["customer_code"],
                company_name=row["company_name"],
                industry_id=ind_map[row["industry_code"]],
                region_id=reg_map[row["region_code"]],
                country=row["country"],
                org_size=row["org_size"],
                account_created_date=date.fromisoformat(row["account_created_date"]),
                status=row["status"],
            )
            session.add(cust)
            session.flush()
            session.add(
                RepAssignment(
                    customer_id=cust.id,
                    sales_rep_id=rep_map[row["assigned_rep_code"]],
                    assigned_date=date.fromisoformat(manifest["period_start"]),
                    is_active=True,
                )
            )
            existing_custs[cust.customer_code] = cust.id
            new_custs += 1
        loaded_counts["customers_inserted"] = new_custs

        # Products
        prod_df = pd.read_parquet(data_dir / "products.parquet")
        existing_prods: dict[str, int] = {
            p.sku: p.id
            for p in session.scalars(
                select(Product).where(Product.dataset_version_id == dv.id)
            ).all()
        }
        new_prods = 0
        for row in prod_df.to_dict("records"):
            if row["sku"] in existing_prods:
                continue
            prod = Product(
                dataset_version_id=dv.id,
                sku=row["sku"],
                name=row["name"],
                description=row["description"],
                category_id=cat_map[row["category_code"]],
                subcategory=row["subcategory"],
                list_price=Decimal(str(row["list_price"])),
                unit_cost=Decimal(str(row["unit_cost"])),
                gross_margin_pct=Decimal(str(row["gross_margin_pct"])),
                currency=row["currency"],
                is_consumable=bool(row["is_consumable"]),
                is_available=bool(row["is_available"]),
                is_non_merchandise=False,
                market_applications=row["market_applications"],
            )
            session.add(prod)
            session.flush()
            existing_prods[prod.sku] = prod.id
            new_prods += 1
        loaded_counts["products_inserted"] = new_prods

        # Sales Orders (bulk insert new orders only)
        orders_df = pd.read_parquet(data_dir / "sales_orders.parquet")
        existing_orders: dict[str, int] = {
            o.order_code: o.id
            for o in session.scalars(
                select(SalesOrder).where(SalesOrder.dataset_version_id == dv.id)
            ).all()
        }
        order_objs = []
        for row in orders_df.to_dict("records"):
            if row["order_code"] in existing_orders:
                continue
            order_objs.append(
                {
                    "dataset_version_id": dv.id,
                    "order_code": row["order_code"],
                    "customer_id": existing_custs[row["customer_code"]],
                    "order_date": date.fromisoformat(row["order_date"]),
                    "order_timestamp": datetime.fromisoformat(row["order_timestamp"]),
                    "status": row["status"],
                    "is_cancellation": bool(row["is_cancellation"]),
                    "currency": row["currency"],
                    "gross_sales": Decimal(str(row["gross_sales"])),
                    "discount_amount": Decimal(str(row["discount_amount"])),
                    "net_sales": Decimal(str(row["net_sales"])),
                    "total_cost": Decimal(str(row["total_cost"])),
                    "delivery_status": row["delivery_status"],
                    "country": row["country"],
                }
            )
        if order_objs:
            session.bulk_insert_mappings(SalesOrder.__mapper__, order_objs)
            session.flush()
            existing_orders = {
                o.order_code: o.id
                for o in session.scalars(
                    select(SalesOrder).where(SalesOrder.dataset_version_id == dv.id)
                ).all()
            }
        loaded_counts["orders_inserted"] = len(order_objs)

        # Order Line Items (bulk insert new lines only)
        lines_df = pd.read_parquet(data_dir / "order_line_items.parquet")
        existing_line_codes = set(
            session.scalars(
                select(OrderLineItem.line_code).where(OrderLineItem.dataset_version_id == dv.id)
            ).all()
        )
        line_objs = []
        for row in lines_df.to_dict("records"):
            if row["line_code"] in existing_line_codes:
                continue
            line_objs.append(
                {
                    "dataset_version_id": dv.id,
                    "line_code": row["line_code"],
                    "sales_order_id": existing_orders[row["order_code"]],
                    "customer_id": existing_custs[row["customer_code"]],
                    "product_id": existing_prods[row["sku"]],
                    "quantity": int(row["quantity"]),
                    "unit_price": Decimal(str(row["unit_price"])),
                    "discount_pct": Decimal(str(row["discount_pct"])),
                    "gross_sales": Decimal(str(row["gross_sales"])),
                    "net_sales": Decimal(str(row["net_sales"])),
                    "unit_cost": Decimal(str(row["unit_cost"])),
                    "is_return": bool(row["is_return"]),
                    "original_line_code": row["original_line_code"],
                }
            )
        if line_objs:
            for start in range(0, len(line_objs), 10000):
                session.bulk_insert_mappings(OrderLineItem.__mapper__, line_objs[start : start + 10000])
            session.flush()
        loaded_counts["lines_inserted"] = len(line_objs)

        # Ground truth loaded ONLY into isolated schema sim_truth on PostgreSQL
        if engine.dialect.name == "postgresql":
            truth_df = pd.read_parquet(data_dir / "simulation_ground_truth.parquet")
            existing_truth = set(
                session.scalars(
                    select(SimulationGroundTruth.customer_code).where(
                        SimulationGroundTruth.dataset_version_id == dv.id
                    )
                ).all()
            )
            truth_objs = []
            for row in truth_df.to_dict("records"):
                if row["customer_code"] in existing_truth:
                    continue
                truth_objs.append(
                    {
                        "dataset_version_id": dv.id,
                        "customer_code": row["customer_code"],
                        "latent_cadence": row["latent_cadence"],
                        "latent_growth_rate": float(row["latent_growth_rate"]),
                        "behavior_event_type": row["behavior_event_type"],
                        "transition_date": date.fromisoformat(row["transition_date"])
                        if pd.notna(row["transition_date"]) and row["transition_date"]
                        else None,
                        "parameters_json": {
                            "active_start": row["active_start"],
                            "size_mult": float(row["size_mult"]),
                            "discount_sensitivity": float(row["discount_sensitivity"]),
                        },
                    }
                )
            if truth_objs:
                session.bulk_insert_mappings(SimulationGroundTruth.__mapper__, truth_objs)
                session.flush()
            loaded_counts["sim_truth_inserted"] = len(truth_objs)

        run.status = "succeeded"
        run.finished_at = datetime.now(UTC)
        run.records_loaded = sum(loaded_counts.values())
        session.commit()

    return loaded_counts


def main() -> None:
    parser = argparse.ArgumentParser(description="Load validated synthetic data into database.")
    parser.add_argument("--data-dir", type=Path, default=Path("data/raw/synthetic"))
    parser.add_argument("--config", type=Path, default=Path("config/synthetic.yaml"))
    parser.add_argument("--database-url", type=str, default=None)
    parser.add_argument("--ci-fixture", action="store_true")
    args = parser.parse_args()

    counts = load_synthetic_to_db(
        data_dir=args.data_dir,
        config_path=args.config,
        database_url=args.database_url,
        is_ci_fixture=args.ci_fixture,
    )
    print(json.dumps(counts, indent=2))


if __name__ == "__main__":
    main()
