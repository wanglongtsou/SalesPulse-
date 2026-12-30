"""Automated validation and quality-control reporting for synthetic datasets."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

import pandas as pd
import yaml


def validate_synthetic_dataset(
    data_dir: Path,
    config_path: Path = Path("config/synthetic.yaml"),
    is_ci_fixture: bool = False,
) -> dict[str, Any]:
    """Validate synthetic dataset integrity, allocations, and monetary reconciliation."""
    cfg = yaml.safe_load(config_path.read_text(encoding="utf-8"))
    reps = pd.read_parquet(data_dir / "representatives.parquet")
    products = pd.read_parquet(data_dir / "products.parquet")
    customers = pd.read_parquet(data_dir / "customers.parquet")
    orders = pd.read_parquet(data_dir / "sales_orders.parquet")
    lines = pd.read_parquet(data_dir / "order_line_items.parquet")

    checks: list[dict[str, Any]] = []

    def add_check(name: str, passed: bool, value: Any, detail: str = "") -> None:
        checks.append(
            {
                "check_name": name,
                "passed": bool(passed),
                "metric_value": str(value),
                "detail": detail,
            }
        )

    # 1. Exact rep & customer counts
    add_check(
        "rep_count",
        len(reps) == int(cfg["targets"]["total_reps"]),
        len(reps),
        f"Expected {cfg['targets']['total_reps']} reps",
    )
    expected_custs = (
        int(cfg["ci_fixture"]["total_customers"])
        if is_ci_fixture
        else int(cfg["targets"]["total_customers"])
    )
    add_check(
        "customer_count",
        len(customers) == expected_custs,
        len(customers),
        f"Expected {expected_custs} customers",
    )

    # 2. Unique customer assignment & complete ownership
    unique_cust = customers["customer_code"].nunique() == len(customers)
    all_reps_valid = set(customers["assigned_rep_code"]).issubset(set(reps["code"]))
    no_null_rep = customers["assigned_rep_code"].notna().all()
    add_check(
        "unique_complete_rep_ownership",
        unique_cust and all_reps_valid and no_null_rep,
        f"{customers['customer_code'].nunique()}/{len(customers)}",
    )

    # 3. Exact industry x rep allocation matrix (full dataset)
    if not is_ci_fixture:
        alloc_ok = True
        mismatches: list[str] = []
        pivot = pd.crosstab(customers["industry_code"], customers["assigned_rep_code"])
        for ind in cfg["industries"]:
            ind_code = ind["code"]
            for rep_code, exp_cnt in ind["allocations"].items():
                actual = int(pivot.loc[ind_code, rep_code]) if ind_code in pivot.index and rep_code in pivot.columns else 0
                if actual != int(exp_cnt):
                    alloc_ok = False
                    mismatches.append(f"{ind_code}/{rep_code}: {actual}!={exp_cnt}")
        add_check(
            "exact_industry_rep_matrix",
            alloc_ok,
            "OK" if alloc_ok else f"{len(mismatches)} mismatches",
            "; ".join(mismatches[:8]),
        )

    # 4. Referential integrity
    valid_cust_refs = set(orders["customer_code"]).issubset(set(customers["customer_code"]))
    valid_order_refs = set(lines["order_code"]).issubset(set(orders["order_code"]))
    valid_sku_refs = set(lines["sku"]).issubset(set(products["sku"]))
    add_check(
        "referential_integrity",
        valid_cust_refs and valid_order_refs and valid_sku_refs,
        f"cust={valid_cust_refs}, order={valid_order_refs}, sku={valid_sku_refs}",
    )

    # 5. Date coverage
    p_start = cfg["dataset"]["period_start"]
    p_end = cfg["dataset"]["period_end"]
    min_d = str(orders["order_date"].min())
    max_d = str(orders["order_date"].max())
    add_check(
        "date_coverage_within_period",
        min_d >= p_start and max_d <= p_end,
        f"{min_d} to {max_d}",
        f"Allowed {p_start}..{p_end}",
    )

    # 6. Quantities & return/cancellation handling
    non_ret_pos = bool((lines.loc[~lines["is_return"], "quantity"] > 0).all())
    ret_neg = bool((lines.loc[lines["is_return"], "quantity"] < 0).all()) if lines["is_return"].any() else True
    add_check(
        "quantity_sign_semantics",
        non_ret_pos and ret_neg,
        f"non_return_pos={non_ret_pos}, return_neg={ret_neg}",
    )

    # 7. Monetary reconciliation between orders and sum of line items
    line_agg = lines.groupby("order_code", as_index=False)["net_sales"].sum()
    merged = orders[["order_code", "net_sales"]].merge(
        line_agg, on="order_code", suffixes=("_order", "_lines")
    )
    max_diff = float((merged["net_sales_order"] - merged["net_sales_lines"]).abs().max())
    add_check(
        "order_line_net_sales_reconciliation",
        max_diff < 0.05,
        f"max_diff={max_diff:.4f}",
    )

    # 8. Ground-truth firewall: no latent fields inside customers/orders/lines
    forbidden = {"latent_cadence", "latent_growth_rate", "behavior_event_type", "transition_date"}
    leaked = sorted(
        forbidden.intersection(set(customers.columns) | set(orders.columns) | set(lines.columns))
    )
    add_check(
        "no_ground_truth_in_commercial_tables",
        len(leaked) == 0,
        "clean" if not leaked else f"leaked={leaked}",
    )

    # Summary statistics
    completed_orders = orders.loc[~orders["is_cancellation"]]
    cancelled_orders = orders.loc[orders["is_cancellation"]]
    return_lines = lines.loc[lines["is_return"]]

    report = {
        "all_passed": all(c["passed"] for c in checks),
        "checks": checks,
        "summary": {
            "currency": cfg["dataset"]["currency"],
            "representatives": int(len(reps)),
            "products": int(len(products)),
            "customers": int(len(customers)),
            "orders_total": int(len(orders)),
            "orders_completed": int(len(completed_orders)),
            "orders_cancelled": int(len(cancelled_orders)),
            "line_items_total": int(len(lines)),
            "return_lines": int(len(return_lines)),
            "gross_sales_completed": round(float(completed_orders["gross_sales"].sum()), 2),
            "net_sales_completed": round(float(completed_orders["net_sales"].sum()), 2),
            "date_min": min_d,
            "date_max": max_d,
            "avg_lines_per_order": round(float(len(lines) / max(1, len(orders))), 2),
        },
        "rep_portfolio_counts": customers["assigned_rep_code"].value_counts().sort_index().to_dict(),
        "industry_counts": customers["industry_code"].value_counts().sort_index().to_dict(),
    }
    return report


def main() -> None:
    parser = argparse.ArgumentParser(description="Validate SalesPulse synthetic dataset.")
    parser.add_argument("--data-dir", type=Path, default=Path("data/raw/synthetic"))
    parser.add_argument("--config", type=Path, default=Path("config/synthetic.yaml"))
    parser.add_argument("--report-out", type=Path, default=Path("reports/data_quality/synthetic_quality_report.json"))
    parser.add_argument("--ci-fixture", action="store_true")
    args = parser.parse_args()

    report = validate_synthetic_dataset(args.data_dir, args.config, is_ci_fixture=args.ci_fixture)
    args.report_out.parent.mkdir(parents=True, exist_ok=True)
    args.report_out.write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(json.dumps(report["summary"], indent=2))
    print(f"All checks passed: {report['all_passed']}")
    if not report["all_passed"]:
        for c in report["checks"]:
            if not c["passed"]:
                print(f"FAILED: {c['check_name']} -> {c['metric_value']} ({c['detail']})")
        raise SystemExit(1)


if __name__ == "__main__":
    main()
