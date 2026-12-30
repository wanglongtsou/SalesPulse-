"""Security & authorization regression tests for representative ownership controls."""

from __future__ import annotations

from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select

from apps.api.main import app
from database.models import Customer, RepAssignment, SalesAction, SalesRep
from database.session import get_db, get_session_factory
from pipelines.feature_engineering.baseline_analytics import run_baseline_analytics
from pipelines.transformation.load_synthetic import load_synthetic_to_db


@pytest.fixture()
def api_client(tmp_path: Path):
    db_path = tmp_path / "sec_test.sqlite"
    db_url = f"sqlite:///{db_path.as_posix()}"
    ci_dir = Path("data/reference/ci_fixture")
    cfg = Path("config/synthetic.yaml")

    load_synthetic_to_db(ci_dir, cfg, database_url=db_url, is_ci_fixture=True)
    run_baseline_analytics(database_url=db_url)

    sf = get_session_factory(db_url)

    def _override_db():
        with sf() as s:
            yield s

    app.dependency_overrides[get_db] = _override_db
    yield sf
    app.dependency_overrides.clear()


@pytest.mark.security
def test_unauthenticated_requests_denied(api_client) -> None:
    client = TestClient(app)
    assert client.get("/health").status_code == 200
    assert client.get("/api/v1/demo/personas").status_code == 200
    assert client.get("/api/v1/dashboard").status_code == 401
    assert client.get("/api/v1/customers").status_code == 401
    assert client.get("/api/v1/actions").status_code == 401


@pytest.mark.security
def test_cross_rep_customer_access_and_param_tampering_blocked(api_client) -> None:
    sf = api_client
    with sf() as s:
        rep2 = s.scalar(select(SalesRep).where(SalesRep.rep_code == "REP-02"))
        assert rep2 is not None
        rep2_cust_id = s.scalar(
            select(Customer.id)
            .join(RepAssignment, RepAssignment.customer_id == Customer.id)
            .where(RepAssignment.sales_rep_id == rep2.id)
        )
        assert rep2_cust_id is not None

    client = TestClient(app)
    res = client.post("/api/v1/demo/session", json={"rep_code": "REP-01"})
    assert res.status_code == 200

    # Attempting to view REP-02's customer directly returns 404
    assert client.get(f"/api/v1/customers/{rep2_cust_id}").status_code == 404

    # Supplying ?rep_id=REP-02 in query string MUST NOT leak REP-02's dashboard or customers
    dash_tampered = client.get("/api/v1/dashboard?rep_id=REP-02").json()
    assert dash_tampered["rep_code"] == "REP-01"

    custs = client.get("/api/v1/customers?page_size=100").json()
    returned_ids = {item["id"] for item in custs["items"]}
    assert rep2_cust_id not in returned_ids


@pytest.mark.security
def test_demo_action_updates_are_isolated_per_visitor_session(api_client) -> None:
    sf = api_client
    with sf() as s:
        rep1 = s.scalar(select(SalesRep).where(SalesRep.rep_code == "REP-01"))
        assert rep1 is not None
        action = s.scalar(
            select(SalesAction)
            .where(SalesAction.sales_rep_id == rep1.id)
            .order_by(SalesAction.priority_score.desc())
        )
        assert action is not None
        action_code = action.action_code

    visitor_a = TestClient(app)
    visitor_b = TestClient(app)

    assert visitor_a.post("/api/v1/demo/session", json={"rep_code": "REP-01"}).status_code == 200
    assert visitor_b.post("/api/v1/demo/session", json={"rep_code": "REP-01"}).status_code == 200

    upd = visitor_a.post(
        f"/api/v1/actions/{action_code}/status",
        json={"status": "Completed", "note": "Visitor A simulated outreach"},
    )
    assert upd.status_code == 200
    assert upd.json()["isolated_demo_session"] is True

    # Visitor A sees Completed
    a_items = visitor_a.get("/api/v1/actions?page_size=100").json()["items"]
    a_match = next(x for x in a_items if x["action_code"] == action_code)
    assert a_match["status"] == "Completed"

    # Visitor B is completely unaffected (still sees New)
    b_items = visitor_b.get("/api/v1/actions?page_size=100").json()["items"]
    b_match = next(x for x in b_items if x["action_code"] == action_code)
    assert b_match["status"] == "New"
