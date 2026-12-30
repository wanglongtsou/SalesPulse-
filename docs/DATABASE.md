# Database Architecture (`DATABASE.md`)

SalesPulse uses **PostgreSQL 18** for the full local application and exports a compact, read-only **SQLite** snapshot for the $0/month public demonstration.

## Isolation & Security
- Dedicated database: `salespulse`
- Dedicated role: `salespulse_app`
- Dataset isolation: all commercial and ML tables carry `dataset_version_id` so Synthetic Life Sciences (USD) and UCI Online Retail II (GBP) are never mixed.
- Ground-truth firewall: restricted synthetic behavioral labels live exclusively in schema `sim_truth` (`sim_truth.customer_events`) on PostgreSQL and are never created in SQLite demo snapshots or read by feature engineering pipelines.

## Entity Groups
1. **Data Lineage:** `data_sources`, `dataset_versions`, `ingestion_runs`, `data_quality_checks`
2. **Identity & Ownership:** `roles`, `sales_reps`, `users`, `rep_assignments` (unique active ownership per customer)
3. **Commercial Core:** `industries`, `regions`, `customers`, `product_categories`, `products`, `sales_orders`, `order_line_items`
4. **ML & Explainability:** `model_versions`, `model_evaluations`, `customer_segments`, `reorder_predictions`, `inactivity_predictions`, `anomaly_alerts`, `association_rules`, `product_recommendations`
5. **Operations:** `sales_actions`, `action_history`, `rep_notes`, `audit_logs`, `app_settings`
6. **Restricted (local PG only):** `sim_truth.customer_events`

## Initialization (Native Windows)
```powershell
pwsh -File scripts/setup_db.ps1 -AdminUser postgres -Port 5432
```
Migrations are managed by Alembic (`alembic.ini`, `database/migrations/env.py`).
