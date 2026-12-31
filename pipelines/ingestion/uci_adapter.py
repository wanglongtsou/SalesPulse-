"""Dedicated ingestion & quality-audit adapter for UCI Online Retail II (GBP, CC BY 4.0).

Source: https://archive.ics.uci.edu/dataset/502/online+retail+ii
Citation: Chen, D. (2012). Online Retail II [Dataset]. UCI Machine Learning Repository.
DOI: https://doi.org/10.24432/C5CG6D

Strict rules:
- Preserves raw workbook separately under ``data/raw/uci/`` (gitignored).
- Never assigns fictional industries, sales reps, or invented COGS.
- Audits (does not blindly delete) cancellations, returns, zero prices, missing
  Customer IDs, duplicates, and non-merchandise stock codes.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import urllib.request
import zipfile
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import pandas as pd

UCI_OFFICIAL_PAGE = "https://archive.ics.uci.edu/dataset/502/online+retail+ii"
UCI_DOWNLOAD_URL = "https://archive.ics.uci.edu/static/public/502/online+retail+ii.zip"
NON_MERCHANDISE_CODES = {
    "POST", "DOT", "M", "BANK CHARGES", "ADJUST", "ADJUST2", "CRUK", "D", "C2",
    "S", "AMAZONFEE", "B", "PADS", "GIFT_0001_10", "GIFT_0001_20", "GIFT_0001_30",
    "GIFT_0001_40", "GIFT_0001_50",
}


def _sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def ensure_uci_raw_file(raw_dir: Path = Path("data/raw/uci")) -> Path:
    """Locate existing raw xlsx or download the official UCI Online Retail II archive."""
    raw_dir.mkdir(parents=True, exist_ok=True)
    for candidate in raw_dir.glob("*.xlsx"):
        return candidate

    zip_path = raw_dir / "online_retail_ii.zip"
    if not zip_path.exists():
        print(f"Downloading UCI Online Retail II from {UCI_DOWNLOAD_URL} ...")
        urllib.request.urlretrieve(UCI_DOWNLOAD_URL, zip_path)

    with zipfile.ZipFile(zip_path, "r") as zf:
        zf.extractall(raw_dir)

    for candidate in raw_dir.glob("*.xlsx"):
        return candidate
    raise FileNotFoundError(f"No .xlsx workbook found in {raw_dir} after download.")


def ingest_and_audit_uci(
    xlsx_path: Path | None = None,
    processed_dir: Path = Path("data/processed/uci"),
    report_dir: Path = Path("reports/data_quality"),
) -> dict[str, Any]:
    """Read both sheets, audit quality issues, and emit cleaned Parquet + QA report."""
    src_path = xlsx_path or ensure_uci_raw_file()
    checksum = _sha256(src_path)

    xl = pd.ExcelFile(src_path)
    sheets = xl.sheet_names
    frames = []
    sheet_counts: dict[str, int] = {}
    for sh in sheets:
        df_sh = pd.read_excel(xl, sheet_name=sh)
        sheet_counts[sh] = int(len(df_sh))
        frames.append(df_sh)
    raw = pd.concat(frames, ignore_index=True)

    # Standardize column names
    col_map = {
        "Invoice": "invoice",
        "StockCode": "stock_code",
        "Description": "description",
        "Quantity": "quantity",
        "InvoiceDate": "invoice_date",
        "Price": "unit_price",
        "Customer ID": "customer_id",
        "Country": "country",
    }
    raw = raw.rename(columns={k: v for k, v in col_map.items() if k in raw.columns})
    raw_count = int(len(raw))

    raw["invoice"] = raw["invoice"].astype("string").str.strip()
    raw["stock_code"] = raw["stock_code"].astype("string").str.strip().str.upper()
    raw["description"] = raw["description"].astype("string").str.strip()
    raw["country"] = raw["country"].astype("string").str.strip()
    raw["invoice_date"] = pd.to_datetime(raw["invoice_date"], errors="coerce")
    raw["quantity"] = pd.to_numeric(raw["quantity"], errors="coerce").fillna(0).astype(int)
    raw["unit_price"] = pd.to_numeric(raw["unit_price"], errors="coerce").fillna(0.0)

    dup_count = int(raw.duplicated().sum())
    df = raw.drop_duplicates().copy()

    df["is_cancellation"] = df["invoice"].str.startswith("C", na=False)
    df["is_return_or_neg_qty"] = (df["quantity"] < 0) & (~df["is_cancellation"])
    df["is_non_positive_price"] = df["unit_price"] <= 0
    df["is_missing_customer"] = df["customer_id"].isna()
    df["is_missing_description"] = df["description"].isna()
    df["is_non_merchandise"] = df["stock_code"].isin(NON_MERCHANDISE_CODES) | df["stock_code"].str.startswith("TEST")
    df["line_total_gbp"] = (df["quantity"] * df["unit_price"]).round(2)

    # Customer-level analytical dataset (identified customers, valid date, positive price, merchandise)
    cust_clean = df.loc[
        (~df["is_missing_customer"])
        & (~df["is_non_positive_price"])
        & (~df["is_non_merchandise"])
        & (df["invoice_date"].notna())
    ].copy()
    cust_clean["customer_id"] = cust_clean["customer_id"].astype(int)
    cust_clean["order_date"] = cust_clean["invoice_date"].dt.date

    processed_dir.mkdir(parents=True, exist_ok=True)
    df.to_parquet(processed_dir / "uci_audited_all.parquet", index=False)
    cust_clean.to_parquet(processed_dir / "uci_customer_clean.parquet", index=False)

    completed_lines = cust_clean.loc[(~cust_clean["is_cancellation"]) & (cust_clean["quantity"] > 0)]
    report: dict[str, Any] = {
        "dataset": "UCI Online Retail II",
        "source_url": UCI_OFFICIAL_PAGE,
        "doi": "10.24432/C5CG6D",
        "license": "CC BY 4.0",
        "currency": "GBP",
        "file_name": src_path.name,
        "sha256": checksum,
        "processed_at": datetime.now(UTC).isoformat(),
        "sheets": sheet_counts,
        "raw_row_count": raw_count,
        "exact_duplicates_removed": dup_count,
        "after_dedup_count": int(len(df)),
        "audit_flags": {
            "cancelled_invoices_rows": int(df["is_cancellation"].sum()),
            "negative_qty_non_cancel_rows": int(df["is_return_or_neg_qty"].sum()),
            "non_positive_price_rows": int(df["is_non_positive_price"].sum()),
            "missing_customer_id_rows": int(df["is_missing_customer"].sum()),
            "missing_description_rows": int(df["is_missing_description"].sum()),
            "non_merchandise_rows": int(df["is_non_merchandise"].sum()),
        },
        "customer_clean_summary": {
            "rows": int(len(cust_clean)),
            "completed_positive_rows": int(len(completed_lines)),
            "unique_customers": int(completed_lines["customer_id"].nunique()),
            "unique_invoices": int(completed_lines["invoice"].nunique()),
            "unique_stock_codes": int(completed_lines["stock_code"].nunique()),
            "date_min": str(completed_lines["order_date"].min()),
            "date_max": str(completed_lines["order_date"].max()),
            "completed_revenue_gbp": round(float(completed_lines["line_total_gbp"].sum()), 2),
        },
        "notes": (
            "Cancellations (invoice prefix 'C') and non-merchandise stock codes are excluded "
            "from customer-level purchase events and market basket modeling. Missing Customer ID "
            "rows are retained in uci_audited_all.parquet for aggregate audit only."
        ),
    }

    report_dir.mkdir(parents=True, exist_ok=True)
    (report_dir / "uci_quality_report.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    md_lines = [
        "# UCI Online Retail II — Data Quality Report (GBP)",
        "",
        f"- **Source:** {UCI_OFFICIAL_PAGE} (DOI: `10.24432/C5CG6D`, CC BY 4.0)",
        f"- **File:** `{src_path.name}` (SHA-256: `{checksum[:16]}…`)",
        f"- **Raw Rows:** {raw_count:,} | **Duplicates Removed:** {dup_count:,} | **After Dedup:** {len(df):,}",
        f"- **Clean Customer-Level Rows:** {len(cust_clean):,} ({completed_lines['customer_id'].nunique():,} customers, "
        f"{completed_lines['invoice'].nunique():,} invoices, {completed_lines['stock_code'].nunique():,} SKUs)",
        f"- **Date Range:** `{completed_lines['order_date'].min()}` to `{completed_lines['order_date'].max()}`",
        f"- **Completed Revenue (GBP):** £{completed_lines['line_total_gbp'].sum():,.2f}",
        "",
        "## Audit Exclusions",
        "| Flag | Rows |",
        "| --- | ---: |",
    ]
    for k, v in report["audit_flags"].items():
        md_lines.append(f"| `{k}` | {v:,} |")
    (report_dir / "uci_quality_report.md").write_text("\n".join(md_lines) + "\n", encoding="utf-8")
    return report


def main() -> None:
    parser = argparse.ArgumentParser(description="Ingest & audit UCI Online Retail II dataset.")
    parser.add_argument("--xlsx", type=Path, default=None)
    args = parser.parse_args()
    rep = ingest_and_audit_uci(xlsx_path=args.xlsx)
    print(json.dumps(rep["customer_clean_summary"], indent=2))


if __name__ == "__main__":
    main()
