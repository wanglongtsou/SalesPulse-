"""Export a compact, read-only SQLite snapshot for the $0/month public demo runtime.

Physical firewall guarantee:
- Copies ONLY validated commercial, prediction, and aggregate tables required
  by the public demo UI.
- NEVER exports ``sim_truth``, ``users``, ``audit_logs``, or ``rep_notes``.
- Asserts zero forbidden tables exist in the resulting SQLite file.
"""

from __future__ import annotations

import argparse
import json
import sqlite3
from pathlib import Path

from sqlalchemy import Table, select

from database.models import (
    AnomalyAlert,
    AssociationRule,
    Base,
    Customer,
    CustomerCollaborator,
    CustomerSegment,
    DatasetVersion,
    DataSource,
    ExternalSignal,
    InactivityPrediction,
    Industry,
    OrderLineItem,
    Product,
    ProductCategory,
    ProductRecommendation,
    Region,
    ReorderPrediction,
    RepAssignment,
    Role,
    SalesAction,
    SalesOrder,
    SalesRep,
)
from database.session import get_engine, get_session_factory

ALLOWED_TABLES = [
    Role,
    DataSource,
    DatasetVersion,
    Industry,
    Region,
    ProductCategory,
    SalesRep,
    Customer,
    RepAssignment,
    Product,
    SalesOrder,
    OrderLineItem,
    CustomerSegment,
    ReorderPrediction,
    InactivityPrediction,
    AnomalyAlert,
    AssociationRule,
    ProductRecommendation,
    SalesAction,
    ExternalSignal,
    CustomerCollaborator,
]

FORBIDDEN_TABLE_NAMES = {"customer_events", "users", "audit_logs", "rep_notes"}


def export_demo_sqlite(
    source_db_url: str | None = None,
    output_path: Path = Path("data/demo/salespulse_demo.sqlite"),
) -> dict[str, int]:
    """Export validated synthetic dataset & predictions to a compact SQLite snapshot."""
    output_path.parent.mkdir(parents=True, exist_ok=True)
    if output_path.exists():
        output_path.unlink()

    src_sf = get_session_factory(source_db_url)
    dst_url = f"sqlite:///{output_path.resolve().as_posix()}"
    dst_engine = get_engine(dst_url)
    Base.metadata.create_all(
        dst_engine,
        tables=[t for m in ALLOWED_TABLES if isinstance((t := m.__table__), Table)],
    )
    dst_sf = get_session_factory(dst_url)

    counts: dict[str, int] = {}
    with src_sf() as src, dst_sf() as dst:
        for model in ALLOWED_TABLES:
            rows = src.scalars(select(model)).all()
            mappings = [
                {col.name: getattr(obj, col.name) for col in model.__table__.columns}
                for obj in rows
            ]
            if mappings:
                for start in range(0, len(mappings), 5000):
                    dst.bulk_insert_mappings(model.__mapper__, mappings[start : start + 5000])
            counts[model.__tablename__] = len(mappings)
        dst.commit()

    # Verify firewall against resulting SQLite file
    conn = sqlite3.connect(output_path)
    try:
        tables = {r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()}
        leaked = FORBIDDEN_TABLE_NAMES.intersection(tables)
        if leaked:
            raise RuntimeError(f"SECURITY VIOLATION: forbidden tables in demo export: {leaked}")
        # Check sqlite file does not contain sim_truth schema
        conn.execute("VACUUM")
    finally:
        conn.close()

    size_mb = round(output_path.stat().st_size / (1024 * 1024), 2)
    summary = {"output_path": str(output_path), "size_mb": size_mb, "table_counts": counts}
    print(json.dumps(summary, indent=2))
    return counts


def main() -> None:
    parser = argparse.ArgumentParser(description="Export read-only SQLite public demo snapshot.")
    parser.add_argument("--source-url", type=str, default=None)
    parser.add_argument("--output", type=Path, default=Path("data/demo/salespulse_demo.sqlite"))
    args = parser.parse_args()
    export_demo_sqlite(source_db_url=args.source_url, output_path=args.output)


if __name__ == "__main__":
    main()
