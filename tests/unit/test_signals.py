"""Unit & security tests for Phase 8 Signal Intelligence, Seed & Grow, and NIH client."""

from __future__ import annotations

from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select

from apps.api.main import app
from apps.api.services.nih_client import clear_nih_cache, search_nih_grants
from database.models import CustomerCollaborator, ExternalSignal, RepAssignment, SalesRep
from database.session import get_db, get_session_factory
from pipelines.generation.signal_generator import generate_and_load_signals
from pipelines.transformation.load_synthetic import load_synthetic_to_db
from recommendation_engine.signal_matcher import (
    compute_seed_and_grow_score,
    match_signal_to_categories,
)


@pytest.mark.unit
def test_signal_matcher_returns_keyword_evidence() -> None:
    text = "Federal grant for oncology biomarker immunoassay using monoclonal antibody and cell culture."
    matches = match_signal_to_categories(text, max_categories=3)
    codes = [m["category_code"] for m in matches]
    assert "antibodies_antigens" in codes
    assert all(len(m["matched_keywords"]) > 0 for m in matches)
    assert match_signal_to_categories("") == []


@pytest.mark.unit
def test_seed_and_grow_prioritizes_small_labs() -> None:
    cats = match_signal_to_categories("oncology antibody immunoassay grant", max_categories=2)
    small_score, small_tier, _ = compute_seed_and_grow_score(
        "Small", "government_grant", 1_500_000, cats, whitespace_ratio=1.0
    )
    ent_score, _, _ = compute_seed_and_grow_score(
        "Enterprise", "government_grant", 1_500_000, cats, whitespace_ratio=1.0
    )
    assert small_score > ent_score
    assert small_tier == "High Potential Seed"


@pytest.mark.unit
def test_nih_client_caches_and_matches_categories() -> None:
    clear_nih_cache()
    fake_resp = MagicMock()
    fake_resp.json.return_value = {
        "meta": {"total": 1},
        "results": [
            {
                "appl_id": 123456,
                "project_num": "1R01CA000001-01",
                "project_title": "Cancer Immunotherapy Biomarker Assay",
                "abstract_text": "Developing monoclonal antibody detection in cell culture.",
                "award_amount": 750000,
                "fiscal_year": 2026,
                "agency_ic_admin": {"abbreviation": "NCI"},
                "organization": {"org_name": "Example University", "org_city": "Boston", "org_state": "MA"},
                "principal_investigators": [{"full_name": "Jane Doe"}],
            }
        ],
    }
    fake_resp.raise_for_status.return_value = None

    mock_client = MagicMock()
    mock_client.__enter__.return_value.post.return_value = fake_resp

    with patch("apps.api.services.nih_client.httpx.Client", return_value=mock_client):
        r1 = search_nih_grants("cancer immunotherapy", limit=5)
        r2 = search_nih_grants("cancer immunotherapy", limit=5)

    assert r1["cached"] is False
    assert r2["cached"] is True
    assert r1["results"][0]["project_url"] == "https://reporter.nih.gov/project-details/123456"
    assert any(c["category_code"] == "antibodies_antigens" for c in r1["results"][0]["matched_categories"])


@pytest.mark.security
def test_cross_territory_collaborators_are_anonymized(tmp_path: Path) -> None:
    db_path = tmp_path / "sig_sec.sqlite"
    db_url = f"sqlite:///{db_path.as_posix()}"
    load_synthetic_to_db(Path("data/reference/ci_fixture"), Path("config/synthetic.yaml"), database_url=db_url, is_ci_fixture=True)
    generate_and_load_signals(database_url=db_url, seed=42, target_signals=60)

    sf = get_session_factory(db_url)

    def _override_db():
        with sf() as s:
            yield s

    app.dependency_overrides[get_db] = _override_db
    try:
        client = TestClient(app)
        assert client.get("/api/v1/signals").status_code == 401
        assert client.post("/api/v1/demo/session", json={"rep_code": "REP-01"}).status_code == 200
        res = client.get("/api/v1/signals")
        assert res.status_code == 200
        data = res.json()

        with sf() as s:
            rep1 = s.scalar(select(SalesRep).where(SalesRep.rep_code == "REP-01"))
            assert rep1 is not None
            rep1_cids = set(
                s.scalars(
                    select(RepAssignment.customer_id).where(
                        RepAssignment.sales_rep_id == rep1.id, RepAssignment.is_active.is_(True)
                    )
                ).all()
            )
            assert s.query(ExternalSignal).count() > 0
            assert s.query(CustomerCollaborator).count() > 0

        for item in data["items"]:
            assert item["customer_id"] in rep1_cids
            for col in item["collaborators"]:
                if col["is_in_my_portfolio"]:
                    assert col["collaborator_customer_id"] in rep1_cids
                else:
                    assert col["collaborator_customer_id"] is None
                    assert col["territory_note"] == "Managed by another territory"
    finally:
        app.dependency_overrides.clear()
