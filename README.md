# SalesPulse

**Proactive Sales Intelligence & Decision Support Platform for Life Sciences**

> **Live Demo ($0/mo Render Free):** https://salespulse-web-yn2w.onrender.com/ *(allow ~20–60s cold start if idle)*
>
> **Disclosure:** SalesPulse is an independent predictive sales intelligence portfolio project using exclusively **synthetic life sciences data (USD)** and the publicly licensed **UCI Online Retail II dataset (GBP, CC BY 4.0)**. It is not affiliated with any former employer and contains no proprietary company, pricing, or customer information.

---

## Why SalesPulse?

Traditional sales dashboards describe *what already happened*. SalesPulse goes further by turning transactional purchasing history into **prioritized, explainable next actions**—helping B2B life sciences sales representatives spot upcoming/overdue reorders, detect abnormal buying shifts, flag 90-day inactivity risk, and uncover cross-selling opportunities.

## Key Engineering & Analytical Highlights

- **Dual-Dataset Strategy (Strictly Isolated):**
  - **Dataset A — Synthetic Life Sciences B2B (USD):** 1,000 accounts · 4 representative portfolios · 8 industries · 250 products (13 categories) · 52,375 orders · 163,546 line items · 36 months (`2023-12-01`..`2026-11-30`).
  - **Dataset B — UCI Online Retail II (GBP, CC BY 4.0):** 1,067,371 raw rows audited → 794,165 clean customer rows · 5,852 customers · 36,594 invoices · 4,620 SKUs · £17,068,582.72 completed revenue (`2009-12-01`..`2011-12-09`).
- **Chronological Validation & Analytical Rigor:** Point-in-time-correct feature engineering (`order_date <= ref_date`), zero temporal leakage, transparent baselines for every ML model, honest metric-driven selection, and non-causal SHAP attributions.
- **Physical Ground-Truth Firewall:** Simulation labels reside exclusively in PostgreSQL schema `sim_truth` and are physically excluded from feature matrices, API responses, and the exported read-only SQLite public demo snapshot.
- **Security & Rep-Scoped Authorization:** Signed `HttpOnly; SameSite=Lax` persona sessions enforce representative ownership in backend SQL queries—ignoring client-supplied `rep_id` parameters, returning `404` on cross-rep IDs, and isolating public visitor action simulations in per-session overlays.
- **Modern Full-Stack Architecture:** FastAPI + SQLAlchemy 2 + PostgreSQL 18 (local) / read-only SQLite (public demo), Next.js 15 + React 19 + TypeScript + Tailwind CSS + Recharts, Docker, Render Free blueprint, and GitHub Actions CI.

---

## Verified Out-of-Time Model Results

> Synthetic metrics are **not** proof of real-world life sciences performance. UCI metrics are in **GBP** on UK online retail transactions and must **not** be represented as equivalent life sciences performance.

### Dataset A — Synthetic Life Sciences (USD, Untouched Test Snapshot `2026-08-31`)
| Module | Selected Model | Metric vs. Transparent Baseline |
| --- | --- | --- |
| Reorder Prediction (30d) | `random_forest` | PR-AUC **`0.7129`** vs. `0.3398` · ROC-AUC **`0.7944`** · Brier **`0.1755`** |
| Inactivity Risk (90d) | `random_forest` | PR-AUC **`0.8655`** vs. `0.5509` · ROC-AUC **`0.9721`** · Brier **`0.0369`** |
| Customer Segmentation | K-Means (`k=4`) | Silhouette **`0.3073`** · Stability ARI **`1.0000`** |
| Anomaly Intelligence | Robust Z + IsolationForest | 261 alerts (111 positive growth, 150 negative deviations) |
| Market Basket | FP-Growth | 59 rules across 51,206 orders · top lift **`22.657×`** |
| Next-Best-Product | `hybrid_cosine_popularity` | NDCG@5 **`0.0668`** vs. `0.0516` · Coverage **`41.2%`** vs. `3.2%` |

### Dataset B — UCI Online Retail II (GBP, Backtest Snapshot `2011-08-31`)
| Module | Selected Model | Metric vs. Transparent Baseline |
| --- | --- | --- |
| Reorder Prediction (30d) | `random_forest` | PR-AUC **`0.3172`** vs. `0.0693` · ROC-AUC **`0.7621`** · Brier **`0.0753`** |
| Inactivity Risk (90d) | `logistic_regression` | PR-AUC **`0.6668`** vs. `0.6196` · Brier **`0.2151`** *(outperformed RF & LightGBM)* |
| Customer Segmentation | K-Means (`k=4`) | Silhouette **`0.3154`** · Stability ARI **`0.9925`** |
| Anomaly Intelligence | Robust Z + IsolationForest | 926 alerts (52 positive, 874 negative) |
| Market Basket | FP-Growth | 200 rules across 29,534 orders · top lift **`54.522×`** |
| Next-Best-Product | `hybrid_cosine_popularity` | NDCG@5 **`0.1908`** vs. `0.1455` · HitRate@5 **`29.5%`** · Coverage **`19.8%`** vs. `1.0%` |

---

## Application Pages
| Route | Description |
| --- | --- |
| `/` | Persona Selector (4 fictional sales reps, no registration required) |
| `/dashboard` | Scoped KPIs, 18-month revenue trend, industry breakdown, Top-5 leaderboards |
| `/reorders` | Customer-product replenishment timing, ML `30d Prob.`, cadence-aware contact statuses |
| `/frequency` | Growth surges vs. negative purchasing deviations + Top-10 90-day inactivity risk (SHAP) |
| `/recommendations` | Cross-sell opportunities (excludes purchased items) + FP-Growth market basket rules |
| `/customers` & `/customers/[id]` | Searchable portfolio + full account profile & purchase cycles |
| `/actions` | Prioritized outreach queue (0–100 heuristic) with session-isolated status updates |
| `/models` | Live chronological baseline comparison tables & limitations |
| `/benchmark` | Separate UCI Online Retail II Benchmark Lab (**GBP**) |

---

## Quick Start (Windows + PostgreSQL 18)

```powershell
# 1. Install dependencies
uv sync --python 3.13 --extra dev --extra ml
pnpm.cmd --dir apps/web install

# 2. Initialize isolated database & role
pwsh -File scripts/setup_db.ps1 -AdminUser postgres -Port 5432
Copy-Item .env.example .env   # set POSTGRES_PASSWORD

# 3. Generate, load, and train Synthetic dataset (USD)
uv run python -m pipelines.generation.synthetic_generator
uv run python -m pipelines.validation.synthetic_validator
uv run python -m pipelines.transformation.load_synthetic
uv run python -m pipelines.feature_engineering.baseline_analytics
uv run python -m ml.train_all

# 4. Ingest & benchmark UCI Online Retail II (GBP)
uv run python -m pipelines.ingestion.uci_adapter
uv run python -m ml.train_uci

# 5. Launch backend & frontend (two terminals)
uv run uvicorn apps.api.main:app --host 127.0.0.1 --port 8001 --reload
pnpm.cmd --dir apps/web run dev
# Open http://localhost:3001
```

## Testing & Verification
```powershell
uv run pytest -v                                        # unit, integration, leakage & security tests
uv run ruff check .                                     # Python linting
uv run mypy scripts/export_demo.py apps/api pipelines ml database
pnpm.cmd --dir apps/web run typecheck && pnpm.cmd --dir apps/web run build
```

## Documentation
- [DEMO_WALKTHROUGH.md](docs/DEMO_WALKTHROUGH.md) — 3–5 minute guided demo
- [CASE_STUDY.md](docs/CASE_STUDY.md) — Applied analytics case study
- [DATABASE.md](docs/DATABASE.md) · [DATA_DICTIONARY.md](docs/DATA_DICTIONARY.md) · [SYNTHETIC_DATA.md](docs/SYNTHETIC_DATA.md)
- [SECURITY.md](docs/SECURITY.md) · [DEPLOYMENT.md](docs/DEPLOYMENT.md) · [HOSTING_COSTS.md](docs/HOSTING_COSTS.md) · [INSTALLATION.md](docs/INSTALLATION.md)

## Licensing & Attribution
- Source code: [MIT License](LICENSE).
- UCI Online Retail II dataset is **not** redistributed in this repository; licensed separately under **CC BY 4.0** by Daqing Chen (2012), DOI: `10.24432/C5CG6D`.
