# SalesPulse

**Proactive Sales Intelligence & Decision Support Platform for Life Sciences**

> *Disclosure:* SalesPulse is an independent predictive sales intelligence demonstration using independently generated synthetic life sciences data (USD) and publicly available transactional data from the UCI Online Retail II dataset (GBP, CC BY 4.0). It is not affiliated with any former employer and contains no proprietary company or customer information.

## Current Status
- **Phase 0:** Planning & Architecture — Complete (approved)
- **Phase 1:** Data Foundation — Complete (synthetic dataset: 1,000 customers, 4 reps, 8 industries, 250 products, 52,375 orders, 163,546 line items; all validation checks & tests passing)
- **Phase 2:** Representative Workspace MVP — Ready to start

## Quick Start (Phase 1)
```powershell
# Install Python dependencies
uv sync --python 3.13 --extra dev --extra ml

# Generate & validate synthetic dataset
uv run python -m pipelines.generation.synthetic_generator
uv run python -m pipelines.validation.synthetic_validator

# Initialize local PostgreSQL 18 database & load data (optional when running DB locally)
pwsh -File scripts/setup_db.ps1 -AdminUser postgres -Port 5432
uv run python -m pipelines.transformation.load_synthetic

# Run tests and static checks
uv run pytest -v
uv run ruff check .
uv run mypy pipelines database
```

See [docs/DATABASE.md](docs/DATABASE.md), [docs/DATA_DICTIONARY.md](docs/DATA_DICTIONARY.md), and [docs/SYNTHETIC_DATA.md](docs/SYNTHETIC_DATA.md) as Phase 1 completes.
