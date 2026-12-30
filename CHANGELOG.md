# Changelog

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
