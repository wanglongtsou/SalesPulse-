# Architectural Decisions (`DECISIONS.md`)

## ADR-001: Native Windows PostgreSQL 18 as Primary Local DB
- **Context:** Docker Desktop is not installed on the development machine; PostgreSQL 18 is installed natively.
- **Decision:** Support native PostgreSQL 18 via `scripts/setup_db.ps1` using dedicated database `salespulse` and role `salespulse_app`. Also provide `compose.yaml` later for container portability.

## ADR-002: Dual-Runtime Public Demo (FastAPI + Read-Only SQLite)
- **Context:** Target hosting budget is $0/month. Free cloud PostgreSQL tiers expire (e.g., Render 30-day expiry).
- **Decision:** Train/evaluate locally on PostgreSQL 18, export a compact validated read-only SQLite snapshot for public demo serving, and keep visitor action edits in an isolated per-session in-memory overlay.

## ADR-003: Physical Firewall for Synthetic Ground Truth
- **Context:** Simulation ground truth (`latent_cadence`, `behavior_event_type`, `transition_date`) must never leak into model features or public exports.
- **Decision:** Store ground truth in a separate PostgreSQL schema `sim_truth` and separate raw files (`simulation_ground_truth.parquet`), and enforce exclusion via automated tests.

## ADR-004: Python 3.13 Managed by `uv`
- **Context:** System Python is 3.13.12; `uv` is installed and all scientific/ML wheels (`lightgbm`, `shap`, `pyarrow`, `scipy`, `statsmodels`, `scikit-learn`) resolve cleanly on Python 3.13.
- **Decision:** Constrain `requires-python = ">=3.11,<3.14"` and lock dependencies with `uv.lock`.
