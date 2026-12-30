# Synthetic Life Sciences Data Generation (`SYNTHETIC_DATA.md`)

> All companies, products, representatives, prices, and transactions are completely fictional. Industry patterns are **synthetic simulation assumptions**, not empirical claims about real-world industry behavior.

## Configuration
Defined in `config/synthetic.yaml`:
- **Period:** `2023-12-01` through `2026-11-30` (36 months)
- **Reference date:** `2026-12-01`
- **Currency:** `USD`
- **Counts:** 1,000 customers, 4 representatives, 8 industries, 250 products across 13 categories
- **Seed:** `42` (default full dataset), `123` (CI fixture)

## Allocation Matrix
Exact industry × representative customer allocation (enforced by automated validator):
- Alex Morgan (`REP-01`): 260 accounts (Academic & Research specialization)
- Jordan Chen (`REP-02`): 240 accounts (Pharma & Biotechnology specialization)
- Morgan Patel (`REP-03`): 280 accounts (Healthcare & Public Sector specialization)
- Taylor Brooks (`REP-04`): 220 accounts (Industrial & Distribution specialization)

## Coherent Behaviors
- Log-normal interpurchase intervals per latent cadence (`monthly`, `quarterly`, `semiannual`, `annual`, `irregular`, `one_time`)
- Industry-specific seasonality curves (e.g., academic calendar peaks, government fiscal year-end)
- Multi-product baskets seeded from core preferred portfolios and complementary category bundles
- List price step adjustments (Jan 2025 +3%, Jan 2026 +6% vs. base)
- Injected behavioral events (`growth`, `decline`, `inactive`, `delay`) stored exclusively in `simulation_ground_truth` (`sim_truth.customer_events`)

## Commands
```powershell
# Generate full synthetic dataset
uv run python -m pipelines.generation.synthetic_generator

# Generate small CI fixture
uv run python -m pipelines.generation.synthetic_generator --ci-fixture

# Validate dataset and write quality report
uv run python -m pipelines.validation.synthetic_validator
```
