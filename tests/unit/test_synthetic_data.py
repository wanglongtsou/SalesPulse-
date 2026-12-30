"""Unit tests for synthetic data generation, validation, and reproducibility."""

from __future__ import annotations

from pathlib import Path

import pandas as pd
import pytest

from pipelines.generation.synthetic_generator import generate_synthetic_dataset
from pipelines.validation.synthetic_validator import validate_synthetic_dataset


@pytest.mark.unit
def test_ci_fixture_reproducible_and_valid(tmp_path: Path) -> None:
    cfg = Path("config/synthetic.yaml")
    out1 = tmp_path / "run1"
    out2 = tmp_path / "run2"

    m1 = generate_synthetic_dataset(cfg, out1, seed=99, ci_fixture=True)
    m2 = generate_synthetic_dataset(cfg, out2, seed=99, ci_fixture=True)

    assert m1["row_counts"] == m2["row_counts"]
    assert m1["checksums"]["customers.parquet"] == m2["checksums"]["customers.parquet"]
    assert m1["checksums"]["sales_orders.parquet"] == m2["checksums"]["sales_orders.parquet"]

    report = validate_synthetic_dataset(out1, cfg, is_ci_fixture=True)
    assert report["all_passed"], report["checks"]


@pytest.mark.unit
def test_ground_truth_firewall_in_commercial_tables(tmp_path: Path) -> None:
    cfg = Path("config/synthetic.yaml")
    out = tmp_path / "gt_test"
    generate_synthetic_dataset(cfg, out, seed=42, ci_fixture=True)

    forbidden = {"latent_cadence", "latent_growth_rate", "behavior_event_type", "transition_date"}
    for fname in ("customers.parquet", "sales_orders.parquet", "order_line_items.parquet"):
        cols = set(pd.read_parquet(out / fname).columns)
        assert forbidden.isdisjoint(cols), f"Leaked latent columns in {fname}: {forbidden & cols}"
