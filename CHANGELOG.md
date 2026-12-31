# Changelog

## [1.1.0] - 2026-12-31 (Phase 8 — Signal Intelligence & Seed-and-Grow Engine)
### Added
- Zero-cost, explainable life-sciences ontology matcher & Seed & Grow heuristic scorer (`recommendation_engine/signal_matcher.py`).
- ORM models `ExternalSignal` and `CustomerCollaborator` (`database/models.py`), added to `scripts/export_demo.py` allow-list.
- Reproducible synthetic trigger & collaborator generator (`pipelines/generation/signal_generator.py`).
- Live read-only NIH RePORTER v2 API client (`apps/api/services/nih_client.py`) with 15-min TTL cache and 6s timeout.
- FastAPI endpoints `GET /api/v1/signals` (with cross-territory collaborator anonymization) and `GET /api/v1/signals/nih`.
- Next.js `/signals` page with **Portfolio Signals & Seed & Grow** (Synthetic) and **Live NIH Grant Explorer** (Real Public Data) tabs.
- Unit, caching, and cross-territory security tests (`tests/unit/test_signals.py`).

## [1.0.0] - 2026-12-30 (Phase 7 — Portfolio Finalization & Release)
### Added
- Finalized recruiter-ready `README.md` with verified dual-dataset benchmark tables (Synthetic USD & UCI Online Retail II GBP).
- Guided 3–5 minute demo script (`docs/DEMO_WALKTHROUGH.md`) and applied analytics case study (`docs/CASE_STUDY.md`).

## [0.6.0] - 2026-12-30 (Phase 6 — Production Readiness)
### Added
- Read-only SQLite public demo snapshot exporter (`scripts/export_demo.py`) enforcing physical exclusion of `sim_truth`, `users`, `audit_logs`, and `rep_notes`.
- Dockerfiles (`infrastructure/docker/Dockerfile.{api,web}`), `compose.yaml`, Render Free blueprint (`infrastructure/deployment/render.yaml`), and GitHub Actions CI (`.github/workflows/ci.yml`).
- Operational & security documentation (`docs/SECURITY.md`, `docs/DEPLOYMENT.md`, `docs/HOSTING_COSTS.md`, `docs/INSTALLATION.md`).

## [0.5.0] - 2026-12-30 (Phase 5 — UCI Real-Data Benchmark Lab)
### Added
- Dedicated UCI Online Retail II ingestion & audit adapter (`pipelines/ingestion/uci_adapter.py`) preserving GBP currency, SHA-256 checksum, deduplication, cancellation/return/non-merchandise audit flags, and QA reports.
- Independent chronological benchmark runner (`ml/train_uci.py`) reusing shared ML modules with backtest snapshot `2011-08-31`.
- FastAPI `GET /api/v1/benchmark` endpoint and Next.js `/benchmark` Benchmark Lab UI linked from both the landing page and sidebar.

## [0.4.0] - 2026-12-30 (Phase 4 — Integrated Sales Decision Support)
### Added
- FastAPI rep-scoped endpoints for `/api/v1/anomalies`, `/api/v1/recommendations` (cross-sell + FP-Growth market basket rules), `/api/v1/inactivity` (90d risk + SHAP factors), and `/api/v1/models` (chronological evaluation report).
- Next.js pages: Purchase Frequency & Anomalies (`/frequency`), Product Recommendations & Market Basket (`/recommendations`), Model Insights (`/models`).
- Upgraded `/reorders` to display real ML `30d Prob.` predictions alongside cadence rules.

## [0.3.0] - 2026-12-30 (Phase 3 — Predictive Analytics)
### Added
- Reusable point-in-time feature engineering pipeline (`pipelines/feature_engineering/features.py`) for both Synthetic (USD) and UCI (GBP) datasets with strict `order_date <= ref_date` slicing.
- Six analytical & predictive modules under `ml/`:
  - Module 1: Customer Segmentation (`ml/segmentation/train.py` — K-Means `k=4,5,6` vs RFM baseline, silhouette & ARI stability).
  - Module 2: Reorder Prediction (`ml/reorder/train.py` — 30-day classification comparing median-interval baseline, Logistic Regression, Random Forest, and LightGBM + conditional timing MAE/Median AE).
  - Module 3: Purchase Frequency & Anomaly Intelligence (`ml/anomaly/train.py` — robust z-score/MAD + Isolation Forest distinguishing positive growth surges from negative deviations).
  - Module 4: Customer Health & Inactivity Risk (`ml/inactivity/train.py` — 90-day inactivity comparing recency baseline, Logistic Regression, Random Forest, and LightGBM + non-causal SHAP attributions).
  - Module 5: Market Basket Analysis (`ml/market_basket/train.py` — FP-Growth pair-wise association rules with support, confidence, and lift).
  - Module 6: Next-Best-Product Recommendations (`ml/recommendations/train.py` — popularity baseline vs cosine co-purchase hybrid, excluding already-purchased items, Precision/Recall/NDCG/HitRate@5 & coverage).
- End-to-end training & persistence orchestrator (`ml/train_all.py`) generating JSON & Markdown evaluation reports in `reports/model_evaluation/`.
- Temporal leakage & recommendation exclusion unit tests (`tests/unit/test_ml_leakage.py`).

## [0.2.0] - 2026-12-30 (Phase 2 — Representative Workspace MVP)
### Added
- Automatic `.env` loading via `python-dotenv` in `database/session.py`.
- Phase 2 baseline analytics pipeline (`pipelines/feature_engineering/baseline_analytics.py`): rule-based RFM quintile segmentation, customer-product median-interval reorder baseline with cadence-aware contact statuses, and initial prioritized sales actions.
- FastAPI backend (`apps/api/`) with signed `HttpOnly` persona session cookies, centralized `require_rep_context()` enforcement, isolated per-visitor demo action overlays, and endpoints for personas, dashboard KPIs/trends/leaderboards, customers, customer profile, reorders, and actions.
- Security & authorization regression tests (`tests/security/test_authorization.py`).
- Next.js + TypeScript + Tailwind CSS frontend (`apps/web/`) with SalesPulse Navy/Teal/Slate design system: Persona Selector (`/`), My Dashboard (`/dashboard`), Reorder Intelligence (`/reorders`), Customer Portfolio (`/customers`), Customer Profile (`/customers/[id]`), and My Action Center (`/actions`).

## [0.1.0] - 2026-12-30 (Phase 1 — Data Foundation)
### Added
- Monorepo directory structure, `pyproject.toml`, `uv.lock`, `.gitignore`, `.env.example`, `AGENTS.md`, `LICENSE`.
- Config-driven synthetic life sciences parameters (`config/synthetic.yaml`, `config/thresholds.yaml`, `config/scoring.yaml`).
- Normalized SQLAlchemy 2.0 ORM models with strict `dataset_version_id` isolation and separated `sim_truth` schema (`database/models.py`).
- Alembic migration environment (`alembic.ini`, `database/migrations/env.py`) and native Windows PostgreSQL 18 initialization script (`scripts/setup_db.ps1`).
- Reproducible synthetic data generator (`pipelines/generation/synthetic_generator.py`) with exact 1,000-customer / 4-rep / 8-industry allocation matrix and CI fixture support.
- Automated synthetic data validator (`pipelines/validation/synthetic_validator.py`) and idempotent ETL loader (`pipelines/transformation/load_synthetic.py`).
- Unit and integration tests verifying reproducibility, ground-truth firewall, and ETL idempotency.
- Phase 1 documentation (`docs/DATABASE.md`, `docs/DATA_DICTIONARY.md`, `docs/SYNTHETIC_DATA.md`, `docs/DECISIONS.md`).
