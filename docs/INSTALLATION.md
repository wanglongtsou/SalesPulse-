# Local Installation Guide (`INSTALLATION.md`)

## Primary Path: Native Windows + PostgreSQL 18
```powershell
cd C:\Users\david\Desktop\SalesPulse

# 1. Install Python & Frontend deps
uv sync --python 3.13 --extra dev --extra ml
pnpm.cmd --dir apps/web install

# 2. Initialize isolated SalesPulse DB & role (leaves unrelated DBs untouched)
pwsh -File scripts/setup_db.ps1 -AdminUser postgres -Port 5432
Copy-Item .env.example .env
# Edit .env with your salespulse_app password

# 3. Generate, validate, load, and train synthetic dataset (USD)
uv run python -m pipelines.generation.synthetic_generator
uv run python -m pipelines.validation.synthetic_validator
uv run python -m pipelines.transformation.load_synthetic
uv run python -m pipelines.feature_engineering.baseline_analytics
uv run python -m ml.train_all

# 4. Ingest & benchmark UCI Online Retail II (GBP)
uv run python -m pipelines.ingestion.uci_adapter
uv run python -m ml.train_uci

# 5. Start services (two terminals)
uv run uvicorn apps.api.main:app --host 127.0.0.1 --port 8001 --reload
pnpm.cmd --dir apps/web run dev
# Open http://localhost:3001 (Benchmark Lab: http://localhost:3001/benchmark)
```

## Optional Path: Docker Compose
```bash
docker compose up --build
```
