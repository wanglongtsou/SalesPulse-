# SalesPulse — Persistent Agent Instructions

## Project Rules
- SalesPulse is an independent portfolio project. Never include proprietary employer data, names, acronyms, pricing, or internal logic.
- Keep **Synthetic Life Sciences (USD)** and **UCI Online Retail II (GBP)** strictly isolated. Never mix currencies or training sets.
- Physical firewall: simulation ground truth lives exclusively in schema `sim_truth` (and `data/raw/synthetic/simulation_ground_truth.*`). It must NEVER enter model features, API responses, or public demo exports.
- Enforce representative ownership in backend SQL queries using the verified session context—never trust client-supplied `rep_id`.
- Target hosting cost is **$0/month**. Never provision paid cloud services without explicit user approval.
- Do not modify unrelated databases or PostgreSQL services on this machine. SalesPulse uses dedicated DB `salespulse` and role `salespulse_app`.

## Commands
- Python env: `uv sync --extra dev` (add `--extra ml` for ML modules)
- Tests: `uv run pytest`
- Lint: `uv run ruff check .`
- Type check: `uv run mypy pipelines recommendation_engine ml apps/api`
