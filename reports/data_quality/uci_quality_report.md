# UCI Online Retail II — Data Quality Report (GBP)

- **Source:** https://archive.ics.uci.edu/dataset/502/online+retail+ii (DOI: `10.24432/C5CG6D`, CC BY 4.0)
- **File:** `online_retail_II.xlsx` (SHA-256: `bcbe73b35f5b7bab…`)
- **Raw Rows:** 1,067,371 | **Duplicates Removed:** 34,335 | **After Dedup:** 1,033,036
- **Clean Customer-Level Rows:** 794,165 (5,852 customers, 36,594 invoices, 4,620 SKUs)
- **Date Range:** `2009-12-01` to `2011-12-09`
- **Completed Revenue (GBP):** £17,068,582.72

## Audit Exclusions
| Flag | Rows |
| --- | ---: |
| `cancelled_invoices_rows` | 19,104 |
| `negative_qty_non_cancel_rows` | 3,393 |
| `non_positive_price_rows` | 6,019 |
| `missing_customer_id_rows` | 235,151 |
| `missing_description_rows` | 4,275 |
| `non_merchandise_rows` | 5,807 |
