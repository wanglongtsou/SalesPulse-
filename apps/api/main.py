"""SalesPulse FastAPI backend application (Phase 2 — Representative Workspace MVP)."""

from __future__ import annotations

from datetime import date, timedelta
from typing import Any

from fastapi import Depends, FastAPI, HTTPException, Query, Response, status
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import desc, func, or_, select
from sqlalchemy.orm import Session, aliased

from apps.api.auth.session import (
    RequestContext,
    create_demo_session_token,
    get_demo_overlay,
    require_rep_context,
    set_demo_action_state,
)
from apps.api.config import Settings, get_settings
from apps.api.schemas.models import (
    ActionStatusUpdate,
    DemoSessionRequest,
    MeOut,
    PaginatedResponse,
    PersonaOut,
)
from apps.api.services.nih_client import search_nih_grants
from database.models import (
    ActionHistory,
    AnomalyAlert,
    AssociationRule,
    Customer,
    CustomerCollaborator,
    CustomerSegment,
    DatasetVersion,
    DataSource,
    ExternalSignal,
    InactivityPrediction,
    Industry,
    OrderLineItem,
    Product,
    ProductCategory,
    ProductRecommendation,
    Region,
    ReorderPrediction,
    RepAssignment,
    SalesAction,
    SalesOrder,
    SalesRep,
)
from database.session import get_db

app = FastAPI(
    title="SalesPulse API",
    version="0.2.0",
    description="Proactive Sales Intelligence & Decision Support Platform API (Synthetic USD & UCI GBP isolated).",
)

settings = get_settings()
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_credentials=True,
    allow_methods=["GET", "POST", "OPTIONS"],
    allow_headers=["*"],
)


def _active_synthetic_dv(db: Session) -> DatasetVersion:
    dv = db.scalars(
        select(DatasetVersion)
        .join(DataSource, DataSource.id == DatasetVersion.data_source_id)
        .where(DataSource.source_type == "synthetic", DatasetVersion.status == "active")
        .order_by(DatasetVersion.id.desc())
    ).first()
    if dv is None:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="No active synthetic dataset loaded.",
        )
    return dv


def _rep_customer_ids_subquery(dv_id: int, sales_rep_id: int):
    return (
        select(Customer.id)
        .join(RepAssignment, RepAssignment.customer_id == Customer.id)
        .where(
            Customer.dataset_version_id == dv_id,
            RepAssignment.sales_rep_id == sales_rep_id,
            RepAssignment.is_active.is_(True),
        )
    )


@app.get("/health")
def health(db: Session = Depends(get_db)) -> dict[str, Any]:
    rep_count = db.scalar(select(func.count(SalesRep.id))) or 0
    return {
        "status": "ok",
        "mode": get_settings().app_mode,
        "sales_reps": int(rep_count),
    }


@app.get("/api/v1/demo/personas", response_model=list[PersonaOut])
def list_demo_personas(db: Session = Depends(get_db)) -> list[PersonaOut]:
    dv = _active_synthetic_dv(db)
    rows = db.execute(
        select(
            SalesRep.rep_code,
            SalesRep.full_name,
            SalesRep.specialization,
            SalesRep.bio,
            func.count(RepAssignment.id),
        )
        .outerjoin(
            RepAssignment,
            (RepAssignment.sales_rep_id == SalesRep.id) & (RepAssignment.is_active.is_(True)),
        )
        .outerjoin(
            Customer,
            (Customer.id == RepAssignment.customer_id) & (Customer.dataset_version_id == dv.id),
        )
        .where(SalesRep.is_active.is_(True))
        .group_by(SalesRep.id)
        .order_by(SalesRep.rep_code)
    ).all()
    return [
        PersonaOut(
            rep_code=r[0],
            name=r[1],
            specialization=r[2],
            bio=r[3],
            assigned_customers=int(r[4] or 0),
        )
        for r in rows
    ]


@app.post("/api/v1/demo/session", response_model=MeOut)
def create_demo_session(
    payload: DemoSessionRequest,
    response: Response,
    db: Session = Depends(get_db),
    cfg: Settings = Depends(get_settings),
) -> MeOut:
    rep = db.scalar(
        select(SalesRep).where(SalesRep.rep_code == payload.rep_code, SalesRep.is_active.is_(True))
    )
    if rep is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Persona not found.")

    sid, token = create_demo_session_token(rep.rep_code, cfg)
    response.set_cookie(
        key=cfg.session_cookie_name,
        value=token,
        httponly=True,
        samesite="lax",
        secure=(cfg.app_env == "production"),
        max_age=60 * 60 * 24 * 7,
        path="/",
    )
    return MeOut(
        session_id=sid,
        role="demo_visitor",
        rep_code=rep.rep_code,
        rep_name=rep.full_name,
        specialization=rep.specialization,
        is_demo=True,
    )


@app.get("/api/v1/me", response_model=MeOut)
def get_me(
    ctx: RequestContext = Depends(require_rep_context),
    db: Session = Depends(get_db),
) -> MeOut:
    rep = db.scalar(select(SalesRep).where(SalesRep.id == ctx.sales_rep_id))
    return MeOut(
        session_id=ctx.session_id,
        role=ctx.role,
        rep_code=ctx.rep_code,
        rep_name=ctx.rep_name,
        specialization=rep.specialization if rep else "",
        is_demo=ctx.is_demo,
    )


@app.get("/api/v1/dashboard")
def get_dashboard(
    industry: str | None = Query(default=None),
    ctx: RequestContext = Depends(require_rep_context),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    """Portfolio KPIs, trends, breakdowns, and Top-5 leaderboards strictly scoped to session rep."""
    dv = _active_synthetic_dv(db)
    ref_date: date = dv.reference_date
    recent_start = ref_date - timedelta(days=90)

    cust_q = (
        select(Customer.id)
        .join(RepAssignment, RepAssignment.customer_id == Customer.id)
        .join(Industry, Industry.id == Customer.industry_id)
        .where(
            Customer.dataset_version_id == dv.id,
            RepAssignment.sales_rep_id == ctx.sales_rep_id,
            RepAssignment.is_active.is_(True),
        )
    )
    if industry:
        cust_q = cust_q.where(Industry.code == industry)
    scoped_ids = list(db.scalars(cust_q).all())

    if not scoped_ids:
        return {
            "reference_date": ref_date.isoformat(),
            "currency": "USD",
            "rep_code": ctx.rep_code,
            "rep_name": ctx.rep_name,
            "kpis": {},
            "revenue_trend": [],
            "industry_breakdown": [],
            "contact_status_breakdown": [],
            "category_breakdown": [],
            "leaderboards": {},
            "industries": [],
        }

    # Available industries in rep portfolio (for cascading filter)
    rep_industries = db.execute(
        select(Industry.code, Industry.name, func.count(Customer.id))
        .join(Customer, Customer.industry_id == Industry.id)
        .join(RepAssignment, RepAssignment.customer_id == Customer.id)
        .where(
            Customer.dataset_version_id == dv.id,
            RepAssignment.sales_rep_id == ctx.sales_rep_id,
            RepAssignment.is_active.is_(True),
        )
        .group_by(Industry.code, Industry.name)
        .order_by(desc(func.count(Customer.id)))
    ).all()

    total_customers = len(scoped_ids)
    active_customers = (
        db.scalar(
            select(func.count(func.distinct(SalesOrder.customer_id))).where(
                SalesOrder.dataset_version_id == dv.id,
                SalesOrder.customer_id.in_(scoped_ids),
                SalesOrder.is_cancellation.is_(False),
                SalesOrder.order_date >= recent_start,
            )
        )
        or 0
    )

    order_totals = db.execute(
        select(
            func.count(SalesOrder.id),
            func.coalesce(func.sum(SalesOrder.net_sales), 0),
        ).where(
            SalesOrder.dataset_version_id == dv.id,
            SalesOrder.customer_id.in_(scoped_ids),
            SalesOrder.is_cancellation.is_(False),
        )
    ).one()
    completed_orders = int(order_totals[0] or 0)
    total_net_sales = float(order_totals[1] or 0.0)
    aov = total_net_sales / completed_orders if completed_orders else 0.0

    recent_net_sales = float(
        db.scalar(
            select(func.coalesce(func.sum(SalesOrder.net_sales), 0)).where(
                SalesOrder.dataset_version_id == dv.id,
                SalesOrder.customer_id.in_(scoped_ids),
                SalesOrder.is_cancellation.is_(False),
                SalesOrder.order_date >= recent_start,
            )
        )
        or 0.0
    )

    # Contact status breakdown (customer-product pairs)
    status_rows = db.execute(
        select(ReorderPrediction.contact_status, func.count(ReorderPrediction.id))
        .where(
            ReorderPrediction.dataset_version_id == dv.id,
            ReorderPrediction.customer_id.in_(scoped_ids),
        )
        .group_by(ReorderPrediction.contact_status)
    ).all()
    status_map = {r[0]: int(r[1]) for r in status_rows}

    # Monthly revenue trend (trailing 18 months via Python grouping for DB portability)
    trend_start = ref_date - timedelta(days=548)
    raw_orders = db.execute(
        select(SalesOrder.order_date, SalesOrder.net_sales, SalesOrder.customer_id).where(
            SalesOrder.dataset_version_id == dv.id,
            SalesOrder.customer_id.in_(scoped_ids),
            SalesOrder.is_cancellation.is_(False),
            SalesOrder.order_date >= trend_start,
        )
    ).all()
    monthly: dict[str, dict[str, Any]] = {}
    for od, ns, cid in raw_orders:
        ym = f"{od.year}-{od.month:02d}"
        bucket = monthly.setdefault(ym, {"month": ym, "net_sales": 0.0, "orders": 0, "custs": set()})
        bucket["net_sales"] += float(ns)
        bucket["orders"] += 1
        bucket["custs"].add(cid)
    revenue_trend = [
        {
            "month": k,
            "net_sales": round(v["net_sales"], 2),
            "orders": v["orders"],
            "active_customers": len(v["custs"]),
        }
        for k, v in sorted(monthly.items())
    ]

    # Industry breakdown (net sales)
    ind_sales = db.execute(
        select(
            Industry.code,
            Industry.name,
            func.count(func.distinct(Customer.id)),
            func.coalesce(func.sum(SalesOrder.net_sales), 0),
        )
        .join(Customer, Customer.industry_id == Industry.id)
        .outerjoin(
            SalesOrder,
            (SalesOrder.customer_id == Customer.id)
            & (SalesOrder.dataset_version_id == dv.id)
            & (SalesOrder.is_cancellation.is_(False)),
        )
        .where(Customer.id.in_(scoped_ids))
        .group_by(Industry.code, Industry.name)
        .order_by(desc(func.coalesce(func.sum(SalesOrder.net_sales), 0)))
    ).all()

    # Category breakdown
    cat_sales = db.execute(
        select(ProductCategory.name, func.coalesce(func.sum(OrderLineItem.net_sales), 0))
        .join(Product, Product.category_id == ProductCategory.id)
        .join(OrderLineItem, OrderLineItem.product_id == Product.id)
        .join(SalesOrder, SalesOrder.id == OrderLineItem.sales_order_id)
        .where(
            OrderLineItem.dataset_version_id == dv.id,
            OrderLineItem.customer_id.in_(scoped_ids),
            SalesOrder.is_cancellation.is_(False),
        )
        .group_by(ProductCategory.name)
        .order_by(desc(func.coalesce(func.sum(OrderLineItem.net_sales), 0)))
        .limit(8)
    ).all()

    # Top-5 leaderboards
    def _top_actions(contact_statuses: list[str]) -> list[dict[str, Any]]:
        rows = db.execute(
            select(SalesAction, Customer.company_name, Industry.name, Product.name)
            .join(Customer, Customer.id == SalesAction.customer_id)
            .join(Industry, Industry.id == Customer.industry_id)
            .outerjoin(Product, Product.id == SalesAction.product_id)
            .where(
                SalesAction.dataset_version_id == dv.id,
                SalesAction.sales_rep_id == ctx.sales_rep_id,
                SalesAction.customer_id.in_(scoped_ids),
                SalesAction.contact_status.in_(contact_statuses),
            )
            .order_by(desc(SalesAction.priority_score))
            .limit(5)
        ).all()
        return [
            {
                "action_code": a.action_code,
                "customer_id": a.customer_id,
                "customer_name": cname,
                "industry": iname,
                "product_name": pname,
                "contact_status": a.contact_status,
                "priority_score": a.priority_score,
                "priority_tier": a.priority_tier,
                "recommended_action": a.recommended_action,
                "historical_net_sales": float(a.historical_net_sales),
                "explanation": a.explanation,
            }
            for a, cname, iname, pname in rows
        ]

    # Top-5 overdue recurring products
    overdue_rows = db.execute(
        select(
            ReorderPrediction,
            Customer.company_name,
            Product.name,
            Product.sku,
        )
        .join(Customer, Customer.id == ReorderPrediction.customer_id)
        .join(Product, Product.id == ReorderPrediction.product_id)
        .where(
            ReorderPrediction.dataset_version_id == dv.id,
            ReorderPrediction.customer_id.in_(scoped_ids),
            ReorderPrediction.contact_status == "Contact Now",
            ReorderPrediction.days_until_reorder < 0,
        )
        .order_by(ReorderPrediction.days_until_reorder.asc())
        .limit(5)
    ).all()

    return {
        "reference_date": ref_date.isoformat(),
        "currency": "USD",
        "rep_code": ctx.rep_code,
        "rep_name": ctx.rep_name,
        "kpis": {
            "assigned_customers": total_customers,
            "active_customers_90d": int(active_customers),
            "completed_orders": completed_orders,
            "total_net_sales": round(total_net_sales, 2),
            "recent_net_sales_90d": round(recent_net_sales, 2),
            "average_order_value": round(aov, 2),
            "contact_now_pairs": status_map.get("Contact Now", 0),
            "contact_soon_pairs": status_map.get("Contact Soon", 0),
            "reengage_pairs": status_map.get("Re-engage", 0),
            "nurture_pairs": status_map.get("Nurture", 0),
        },
        "revenue_trend": revenue_trend,
        "industry_breakdown": [
            {"code": c, "name": n, "customers": int(cnt), "net_sales": round(float(ns), 2)}
            for c, n, cnt, ns in ind_sales
        ],
        "contact_status_breakdown": [
            {"status": k, "count": v}
            for k, v in sorted(status_map.items(), key=lambda item: -item[1])
        ],
        "category_breakdown": [
            {"name": n, "net_sales": round(float(ns), 2)} for n, ns in cat_sales
        ],
        "leaderboards": {
            "immediate_attention": _top_actions(["Contact Now"]),
            "approaching_reorder": _top_actions(["Contact Soon"]),
            "reengage_opportunities": _top_actions(["Re-engage"]),
            "overdue_products": [
                {
                    "customer_id": rp.customer_id,
                    "customer_name": cname,
                    "product_name": pname,
                    "sku": sku,
                    "days_overdue": round(abs(float(rp.days_until_reorder or 0)), 1),
                    "median_interval_days": rp.median_interval_days,
                    "explanation": rp.explanation,
                }
                for rp, cname, pname, sku in overdue_rows
            ],
        },
        "industries": [
            {"code": c, "name": n, "count": int(cnt)} for c, n, cnt in rep_industries
        ],
    }


@app.get("/api/v1/customers", response_model=PaginatedResponse)
def list_customers(
    search: str | None = Query(default=None),
    industry: str | None = Query(default=None),
    segment: str | None = Query(default=None),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=25, ge=1, le=100),
    ctx: RequestContext = Depends(require_rep_context),
    db: Session = Depends(get_db),
) -> PaginatedResponse:
    dv = _active_synthetic_dv(db)

    q = (
        select(
            Customer.id,
            Customer.customer_code,
            Customer.company_name,
            Industry.code.label("industry_code"),
            Industry.name.label("industry_name"),
            Region.name.label("region_name"),
            Customer.org_size,
            Customer.account_created_date,
            CustomerSegment.segment_label,
            CustomerSegment.recency_days,
            CustomerSegment.frequency_events,
            CustomerSegment.monetary_value,
            CustomerSegment.rfm_score,
        )
        .join(RepAssignment, RepAssignment.customer_id == Customer.id)
        .join(Industry, Industry.id == Customer.industry_id)
        .outerjoin(Region, Region.id == Customer.region_id)
        .outerjoin(
            CustomerSegment,
            (CustomerSegment.customer_id == Customer.id)
            & (CustomerSegment.dataset_version_id == dv.id),
        )
        .where(
            Customer.dataset_version_id == dv.id,
            RepAssignment.sales_rep_id == ctx.sales_rep_id,
            RepAssignment.is_active.is_(True),
        )
    )
    if industry:
        q = q.where(Industry.code == industry)
    if segment:
        q = q.where(CustomerSegment.segment_label == segment)
    if search:
        like = f"%{search.strip()}%"
        q = q.where(or_(Customer.company_name.ilike(like), Customer.customer_code.ilike(like)))

    total = db.scalar(select(func.count()).select_from(q.subquery())) or 0
    rows = db.execute(
        q.order_by(desc(CustomerSegment.monetary_value))
        .offset((page - 1) * page_size)
        .limit(page_size)
    ).all()

    action_counts = dict(
        db.execute(
            select(SalesAction.customer_id, func.count(SalesAction.id))
            .where(
                SalesAction.dataset_version_id == dv.id,
                SalesAction.sales_rep_id == ctx.sales_rep_id,
            )
            .group_by(SalesAction.customer_id)
        ).all()
    )

    items = [
        {
            "id": r.id,
            "customer_code": r.customer_code,
            "company_name": r.company_name,
            "industry_code": r.industry_code,
            "industry_name": r.industry_name,
            "region_name": r.region_name,
            "org_size": r.org_size,
            "account_created_date": r.account_created_date.isoformat() if r.account_created_date else None,
            "segment_label": r.segment_label or "Unsegmented",
            "recency_days": r.recency_days,
            "frequency_events": r.frequency_events or 0,
            "monetary_value": float(r.monetary_value or 0.0),
            "rfm_score": r.rfm_score,
            "action_count": int(action_counts.get(r.id, 0)),
        }
        for r in rows
    ]
    return PaginatedResponse(items=items, total=int(total), page=page, page_size=page_size)


@app.get("/api/v1/customers/{customer_id}")
def get_customer_detail(
    customer_id: int,
    ctx: RequestContext = Depends(require_rep_context),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    """Return customer profile ONLY if assigned to the current session's rep (else 404)."""
    dv = _active_synthetic_dv(db)
    row = db.execute(
        select(Customer, Industry.name, Region.name, CustomerSegment)
        .join(RepAssignment, RepAssignment.customer_id == Customer.id)
        .join(Industry, Industry.id == Customer.industry_id)
        .outerjoin(Region, Region.id == Customer.region_id)
        .outerjoin(
            CustomerSegment,
            (CustomerSegment.customer_id == Customer.id)
            & (CustomerSegment.dataset_version_id == dv.id),
        )
        .where(
            Customer.id == customer_id,
            Customer.dataset_version_id == dv.id,
            RepAssignment.sales_rep_id == ctx.sales_rep_id,
            RepAssignment.is_active.is_(True),
        )
    ).first()
    if row is None:
        # Return 404 (not 403) to avoid confirming existence of other reps' customer IDs
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Customer not found.")

    cust, ind_name, reg_name, seg = row

    recent_orders = db.execute(
        select(SalesOrder)
        .where(
            SalesOrder.dataset_version_id == dv.id,
            SalesOrder.customer_id == cust.id,
        )
        .order_by(desc(SalesOrder.order_date))
        .limit(20)
    ).scalars().all()

    reorders = db.execute(
        select(ReorderPrediction, Product.name, Product.sku, ProductCategory.name)
        .join(Product, Product.id == ReorderPrediction.product_id)
        .join(ProductCategory, ProductCategory.id == Product.category_id)
        .where(
            ReorderPrediction.dataset_version_id == dv.id,
            ReorderPrediction.customer_id == cust.id,
        )
        .order_by(ReorderPrediction.days_until_reorder.asc().nullslast())
        .limit(30)
    ).all()

    actions = db.execute(
        select(SalesAction)
        .where(
            SalesAction.dataset_version_id == dv.id,
            SalesAction.customer_id == cust.id,
            SalesAction.sales_rep_id == ctx.sales_rep_id,
        )
        .order_by(desc(SalesAction.priority_score))
        .limit(20)
    ).scalars().all()

    return {
        "customer": {
            "id": cust.id,
            "customer_code": cust.customer_code,
            "company_name": cust.company_name,
            "industry": ind_name,
            "region": reg_name,
            "org_size": cust.org_size,
            "account_created_date": cust.account_created_date.isoformat() if cust.account_created_date else None,
            "segment_label": seg.segment_label if seg else "Unsegmented",
            "rfm_score": seg.rfm_score if seg else None,
            "recency_days": seg.recency_days if seg else None,
            "frequency_events": seg.frequency_events if seg else 0,
            "monetary_value": float(seg.monetary_value) if seg else 0.0,
            "segment_explanation": seg.explanation if seg else None,
        },
        "recent_orders": [
            {
                "order_code": o.order_code,
                "order_date": o.order_date.isoformat(),
                "status": o.status,
                "gross_sales": float(o.gross_sales),
                "net_sales": float(o.net_sales),
            }
            for o in recent_orders
        ],
        "reorders": [
            {
                "product_id": rp.product_id,
                "product_name": pname,
                "sku": sku,
                "category": cname,
                "last_purchase_date": rp.last_purchase_date.isoformat(),
                "event_count": rp.event_count,
                "days_since_last": rp.days_since_last,
                "median_interval_days": rp.median_interval_days,
                "days_until_reorder": rp.days_until_reorder,
                "frequency_class": rp.frequency_class,
                "contact_status": rp.contact_status,
                "explanation": rp.explanation,
            }
            for rp, pname, sku, cname in reorders
        ],
        "actions": [
            {
                "action_code": a.action_code,
                "action_category": a.action_category,
                "contact_status": a.contact_status,
                "recommended_action": a.recommended_action,
                "priority_score": a.priority_score,
                "priority_tier": a.priority_tier,
                "status": a.status,
                "explanation": a.explanation,
            }
            for a in actions
        ],
    }


@app.get("/api/v1/reorders", response_model=PaginatedResponse)
def list_reorders(
    contact_status: str | None = Query(default=None),
    industry: str | None = Query(default=None),
    search: str | None = Query(default=None),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=25, ge=1, le=100),
    ctx: RequestContext = Depends(require_rep_context),
    db: Session = Depends(get_db),
) -> PaginatedResponse:
    dv = _active_synthetic_dv(db)
    scoped_sub = _rep_customer_ids_subquery(dv.id, ctx.sales_rep_id)

    q = (
        select(
            ReorderPrediction,
            Customer.company_name,
            Customer.customer_code,
            Industry.name.label("industry_name"),
            Product.name.label("product_name"),
            Product.sku,
        )
        .join(Customer, Customer.id == ReorderPrediction.customer_id)
        .join(Industry, Industry.id == Customer.industry_id)
        .join(Product, Product.id == ReorderPrediction.product_id)
        .where(
            ReorderPrediction.dataset_version_id == dv.id,
            ReorderPrediction.customer_id.in_(scoped_sub),
        )
    )
    if contact_status:
        q = q.where(ReorderPrediction.contact_status == contact_status)
    if industry:
        q = q.where(Industry.code == industry)
    if search:
        like = f"%{search.strip()}%"
        q = q.where(or_(Customer.company_name.ilike(like), Product.name.ilike(like), Product.sku.ilike(like)))

    total = db.scalar(select(func.count()).select_from(q.subquery())) or 0
    rows = db.execute(
        q.order_by(ReorderPrediction.days_until_reorder.asc().nullslast())
        .offset((page - 1) * page_size)
        .limit(page_size)
    ).all()

    items = [
        {
            "customer_id": rp.customer_id,
            "customer_code": ccode,
            "customer_name": cname,
            "industry": iname,
            "product_id": rp.product_id,
            "product_name": pname,
            "sku": sku,
            "last_purchase_date": rp.last_purchase_date.isoformat(),
            "event_count": rp.event_count,
            "days_since_last": rp.days_since_last,
            "median_interval_days": rp.median_interval_days,
            "expected_reorder_date": rp.expected_reorder_date.isoformat() if rp.expected_reorder_date else None,
            "days_until_reorder": rp.days_until_reorder,
            "cycle_progress": rp.cycle_progress,
            "reorder_prob_30d": rp.reorder_prob_30d,
            "frequency_class": rp.frequency_class,
            "contact_status": rp.contact_status,
            "explanation": rp.explanation,
        }
        for rp, cname, ccode, iname, pname, sku in rows
    ]
    return PaginatedResponse(items=items, total=int(total), page=page, page_size=page_size)


@app.get("/api/v1/actions", response_model=PaginatedResponse)
def list_actions(
    status_filter: str | None = Query(default=None, alias="status"),
    priority_tier: str | None = Query(default=None),
    industry: str | None = Query(default=None),
    search: str | None = Query(default=None),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=25, ge=1, le=100),
    ctx: RequestContext = Depends(require_rep_context),
    db: Session = Depends(get_db),
) -> PaginatedResponse:
    dv = _active_synthetic_dv(db)
    q = (
        select(SalesAction, Customer.company_name, Industry.name, Product.name)
        .join(Customer, Customer.id == SalesAction.customer_id)
        .join(Industry, Industry.id == Customer.industry_id)
        .outerjoin(Product, Product.id == SalesAction.product_id)
        .where(
            SalesAction.dataset_version_id == dv.id,
            SalesAction.sales_rep_id == ctx.sales_rep_id,
        )
    )
    if priority_tier:
        q = q.where(SalesAction.priority_tier == priority_tier)
    if industry:
        q = q.where(Industry.code == industry)
    if search:
        like = f"%{search.strip()}%"
        q = q.where(or_(Customer.company_name.ilike(like), SalesAction.recommended_action.ilike(like)))

    overlay = get_demo_overlay(ctx.session_id) if ctx.is_demo else {}
    rows = db.execute(q.order_by(desc(SalesAction.priority_score))).all()

    items: list[dict[str, Any]] = []
    for a, cname, iname, pname in rows:
        ov = overlay.get(a.action_code, {})
        eff_status = ov.get("status", a.status)
        if status_filter and eff_status != status_filter:
            continue
        items.append(
            {
                "action_code": a.action_code,
                "customer_id": a.customer_id,
                "customer_name": cname,
                "industry": iname,
                "product_name": pname,
                "action_category": a.action_category,
                "contact_status": a.contact_status,
                "recommended_action": a.recommended_action,
                "priority_score": a.priority_score,
                "priority_tier": a.priority_tier,
                "historical_net_sales": float(a.historical_net_sales),
                "estimated_value": float(a.estimated_value) if a.estimated_value is not None else None,
                "status": eff_status,
                "notes": ov.get("notes", []),
                "explanation": a.explanation,
                "model_version": a.model_version,
                "reference_date": a.reference_date.isoformat(),
            }
        )

    total = len(items)
    start = (page - 1) * page_size
    return PaginatedResponse(
        items=items[start : start + page_size], total=total, page=page, page_size=page_size
    )


@app.post("/api/v1/actions/{action_code}/status")
def update_action_status(
    action_code: str,
    payload: ActionStatusUpdate,
    ctx: RequestContext = Depends(require_rep_context),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    dv = _active_synthetic_dv(db)
    action = db.scalar(
        select(SalesAction).where(
            SalesAction.action_code == action_code,
            SalesAction.dataset_version_id == dv.id,
            SalesAction.sales_rep_id == ctx.sales_rep_id,
        )
    )
    if action is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Action not found.")

    if ctx.is_demo:
        # Isolated per-visitor session overlay: shared persistent DB is NEVER modified
        set_demo_action_state(ctx.session_id, action_code, payload.status, payload.note)
        return {
            "action_code": action_code,
            "status": payload.status,
            "isolated_demo_session": True,
        }

    prev = action.status
    action.status = payload.status
    db.add(
        ActionHistory(
            sales_action_id=action.id,
            actor_email=f"{ctx.rep_code}@salespulse.local",
            previous_status=prev,
            new_status=payload.status,
            note=payload.note,
        )
    )
    db.commit()
    return {
        "action_code": action_code,
        "status": payload.status,
        "isolated_demo_session": False,
    }


@app.get("/api/v1/anomalies", response_model=PaginatedResponse)
def list_anomalies(
    direction: str | None = Query(default=None),
    severity: str | None = Query(default=None),
    search: str | None = Query(default=None),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=25, ge=1, le=100),
    ctx: RequestContext = Depends(require_rep_context),
    db: Session = Depends(get_db),
) -> PaginatedResponse:
    """List positive growth surges and negative purchasing deviations for session rep."""
    dv = _active_synthetic_dv(db)
    scoped_sub = _rep_customer_ids_subquery(dv.id, ctx.sales_rep_id)
    q = (
        select(AnomalyAlert, Customer.company_name, Industry.name)
        .join(Customer, Customer.id == AnomalyAlert.customer_id)
        .join(Industry, Industry.id == Customer.industry_id)
        .where(
            AnomalyAlert.dataset_version_id == dv.id,
            AnomalyAlert.customer_id.in_(scoped_sub),
        )
    )
    if direction:
        q = q.where(AnomalyAlert.direction == direction)
    if severity:
        q = q.where(AnomalyAlert.severity == severity)
    if search:
        like = f"%{search.strip()}%"
        q = q.where(or_(Customer.company_name.ilike(like), AnomalyAlert.anomaly_type.ilike(like)))

    total = db.scalar(select(func.count()).select_from(q.subquery())) or 0
    rows = db.execute(
        q.order_by(desc(func.abs(AnomalyAlert.deviation_score)))
        .offset((page - 1) * page_size)
        .limit(page_size)
    ).all()
    items = [
        {
            "id": a.id,
            "customer_id": a.customer_id,
            "customer_name": cname,
            "industry": iname,
            "anomaly_type": a.anomaly_type,
            "direction": a.direction,
            "severity": a.severity,
            "observed_value": a.observed_value,
            "expected_value": a.expected_value,
            "deviation_score": a.deviation_score,
            "explanation": a.explanation,
            "reference_date": a.reference_date.isoformat(),
        }
        for a, cname, iname in rows
    ]
    return PaginatedResponse(items=items, total=int(total), page=page, page_size=page_size)


@app.get("/api/v1/recommendations")
def get_recommendations(
    search: str | None = Query(default=None),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=25, ge=1, le=100),
    ctx: RequestContext = Depends(require_rep_context),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    """Return rep-scoped customer cross-sell recommendations and FP-Growth association rules."""
    dv = _active_synthetic_dv(db)
    scoped_sub = _rep_customer_ids_subquery(dv.id, ctx.sales_rep_id)
    prod_rec = aliased(Product)
    prod_orig = aliased(Product)

    q = (
        select(
            ProductRecommendation,
            Customer.company_name,
            Industry.name,
            prod_rec.name.label("rec_name"),
            prod_rec.sku.label("rec_sku"),
            prod_orig.name.label("orig_name"),
        )
        .join(Customer, Customer.id == ProductRecommendation.customer_id)
        .join(Industry, Industry.id == Customer.industry_id)
        .join(prod_rec, prod_rec.id == ProductRecommendation.recommended_product_id)
        .outerjoin(prod_orig, prod_orig.id == ProductRecommendation.originating_product_id)
        .where(
            ProductRecommendation.dataset_version_id == dv.id,
            ProductRecommendation.customer_id.in_(scoped_sub),
            ProductRecommendation.rank <= 3,
        )
    )
    if search:
        like = f"%{search.strip()}%"
        q = q.where(or_(Customer.company_name.ilike(like), prod_rec.name.ilike(like)))

    total = db.scalar(select(func.count()).select_from(q.subquery())) or 0
    rows = db.execute(
        q.order_by(desc(ProductRecommendation.score))
        .offset((page - 1) * page_size)
        .limit(page_size)
    ).all()

    items = [
        {
            "customer_id": r.customer_id,
            "customer_name": cname,
            "industry": iname,
            "recommended_product_id": r.recommended_product_id,
            "recommended_product_name": rname,
            "recommended_sku": rsku,
            "originating_product_name": oname,
            "rank": r.rank,
            "score": r.score,
            "score_type": r.score_type,
            "explanation": r.explanation,
        }
        for r, cname, iname, rname, rsku, oname in rows
    ]

    # Top FP-Growth market basket rules (catalog-level aggregate, no cross-rep leakage)
    p_ant = aliased(Product)
    p_con = aliased(Product)
    rule_rows = db.execute(
        select(
            AssociationRule,
            p_ant.name.label("ant_name"),
            p_con.name.label("con_name"),
        )
        .join(p_ant, p_ant.id == AssociationRule.antecedent_product_id)
        .join(p_con, p_con.id == AssociationRule.consequent_product_id)
        .where(AssociationRule.dataset_version_id == dv.id)
        .order_by(desc(AssociationRule.lift))
        .limit(25)
    ).all()
    rules = [
        {
            "antecedent_name": ant_name,
            "consequent_name": con_name,
            "support": rule.support,
            "confidence": rule.confidence,
            "lift": rule.lift,
            "support_count": rule.support_count,
        }
        for rule, ant_name, con_name in rule_rows
    ]
    return {
        "items": items,
        "total": int(total),
        "page": page,
        "page_size": page_size,
        "association_rules": rules,
    }


@app.get("/api/v1/inactivity", response_model=PaginatedResponse)
def list_inactivity_risk(
    risk_tier: str | None = Query(default=None),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=25, ge=1, le=100),
    ctx: RequestContext = Depends(require_rep_context),
    db: Session = Depends(get_db),
) -> PaginatedResponse:
    dv = _active_synthetic_dv(db)
    scoped_sub = _rep_customer_ids_subquery(dv.id, ctx.sales_rep_id)
    q = (
        select(InactivityPrediction, Customer.company_name, Industry.name)
        .join(Customer, Customer.id == InactivityPrediction.customer_id)
        .join(Industry, Industry.id == Customer.industry_id)
        .where(
            InactivityPrediction.dataset_version_id == dv.id,
            InactivityPrediction.customer_id.in_(scoped_sub),
        )
    )
    if risk_tier:
        q = q.where(InactivityPrediction.risk_tier == risk_tier)
    total = db.scalar(select(func.count()).select_from(q.subquery())) or 0
    rows = db.execute(
        q.order_by(desc(InactivityPrediction.inactivity_prob))
        .offset((page - 1) * page_size)
        .limit(page_size)
    ).all()
    items = [
        {
            "customer_id": ip.customer_id,
            "customer_name": cname,
            "industry": iname,
            "horizon_days": ip.horizon_days,
            "inactivity_prob": ip.inactivity_prob,
            "risk_tier": ip.risk_tier,
            "explanation": ip.explanation,
            "shap_factors": ip.shap_json or [],
        }
        for ip, cname, iname in rows
    ]
    return PaginatedResponse(items=items, total=int(total), page=page, page_size=page_size)


@app.get("/api/v1/models")
def get_model_insights() -> dict[str, Any]:
    """Return latest chronological synthetic model evaluation report (aggregate metrics only)."""
    import json
    from pathlib import Path

    report_path = Path("reports/model_evaluation/synthetic_evaluation_report.json")
    if not report_path.exists():
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Model evaluation report not generated yet. Run `uv run python -m ml.train_all`.",
        )
    data: dict[str, Any] = json.loads(report_path.read_text(encoding="utf-8"))
    return data


@app.get("/api/v1/benchmark")
def get_uci_benchmark() -> dict[str, Any]:
    """Return public UCI Online Retail II (GBP) QA summary and chronological benchmark results."""
    import json
    from pathlib import Path

    qa_path = Path("reports/data_quality/uci_quality_report.json")
    eval_path = Path("reports/model_evaluation/uci_evaluation_report.json")
    return {
        "available": qa_path.exists() or eval_path.exists(),
        "currency": "GBP",
        "source_url": "https://archive.ics.uci.edu/dataset/502/online+retail+ii",
        "doi": "10.24432/C5CG6D",
        "license": "CC BY 4.0",
        "data_quality": json.loads(qa_path.read_text(encoding="utf-8")) if qa_path.exists() else None,
        "evaluation": json.loads(eval_path.read_text(encoding="utf-8")) if eval_path.exists() else None,
    }


@app.get("/api/v1/signals")
def list_portfolio_signals(
    signal_type: str | None = Query(default=None),
    tier: str | None = Query(default=None),
    small_only: bool = Query(default=False),
    search: str | None = Query(default=None),
    ctx: RequestContext = Depends(require_rep_context),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    """Return rep-scoped synthetic external triggers, Seed & Grow scores, and collaborator links.

    Security rule: collaborators owned by OTHER reps are anonymized so zero customer
    names, IDs, or revenue figures leak across territories.
    """
    dv = _active_synthetic_dv(db)
    scoped_sub = _rep_customer_ids_subquery(dv.id, ctx.sales_rep_id)
    q = (
        select(ExternalSignal, Customer.company_name, Customer.org_size, Industry.name)
        .join(Customer, Customer.id == ExternalSignal.customer_id)
        .join(Industry, Industry.id == Customer.industry_id)
        .where(
            ExternalSignal.dataset_version_id == dv.id,
            ExternalSignal.customer_id.in_(scoped_sub),
        )
    )
    if signal_type:
        q = q.where(ExternalSignal.signal_type == signal_type)
    if tier:
        q = q.where(ExternalSignal.seed_and_grow_tier == tier)
    if small_only:
        q = q.where(Customer.org_size == "Small")
    if search:
        like = f"%{search.strip()}%"
        q = q.where(
            or_(
                Customer.company_name.ilike(like),
                ExternalSignal.headline.ilike(like),
                ExternalSignal.summary.ilike(like),
            )
        )

    rows = db.execute(
        q.order_by(desc(ExternalSignal.seed_and_grow_score), desc(ExternalSignal.signal_date))
    ).all()

    lead_ids = [int(s.customer_id) for s, _, _, _ in rows]
    collabs_by_lead: dict[int, list[dict[str, Any]]] = {}
    if lead_ids:
        collab_rows = db.execute(
            select(
                CustomerCollaborator,
                Customer.id,
                Customer.company_name,
                Customer.org_size,
                Industry.name,
                RepAssignment.sales_rep_id,
            )
            .join(Customer, Customer.id == CustomerCollaborator.collaborator_customer_id)
            .join(Industry, Industry.id == Customer.industry_id)
            .join(
                RepAssignment,
                (RepAssignment.customer_id == Customer.id) & (RepAssignment.is_active.is_(True)),
            )
            .where(
                CustomerCollaborator.dataset_version_id == dv.id,
                CustomerCollaborator.lead_customer_id.in_(lead_ids),
            )
        ).all()
        for cc, col_cid, col_name, col_size, col_ind, col_rep_id in collab_rows:
            same_rep = int(col_rep_id) == ctx.sales_rep_id
            collabs_by_lead.setdefault(int(cc.lead_customer_id), []).append(
                {
                    "relationship_type": cc.relationship_type,
                    "is_in_my_portfolio": same_rep,
                    "collaborator_customer_id": int(col_cid) if same_rep else None,
                    "collaborator_name": col_name if same_rep else f"Partner {col_ind} Lab",
                    "org_size": col_size,
                    "industry": col_ind,
                    "territory_note": None if same_rep else "Managed by another territory",
                }
            )

    items = [
        {
            "signal_code": s.signal_code,
            "customer_id": s.customer_id,
            "customer_name": cname,
            "org_size": org_size,
            "industry": iname,
            "signal_type": s.signal_type,
            "headline": s.headline,
            "summary": s.summary,
            "source_name": s.source_name,
            "signal_date": s.signal_date.isoformat(),
            "award_amount_usd": float(s.award_amount_usd) if s.award_amount_usd is not None else None,
            "matched_categories": s.matched_categories_json or [],
            "recommended_skus": s.recommended_skus_json or [],
            "seed_and_grow_score": s.seed_and_grow_score,
            "seed_and_grow_tier": s.seed_and_grow_tier,
            "score_components": s.score_components_json or {},
            "is_synthetic": True,
            "collaborators": collabs_by_lead.get(int(s.customer_id), []),
        }
        for s, cname, org_size, iname in rows
    ]

    high_potential = sum(1 for i in items if i["seed_and_grow_tier"] == "High Potential Seed")
    small_labs = sum(1 for i in items if i["org_size"] == "Small")
    collab_count = sum(len(collabs_by_lead.get(lid, [])) for lid in lead_ids)

    return {
        "rep_code": ctx.rep_code,
        "rep_name": ctx.rep_name,
        "kpis": {
            "total_signals": len(items),
            "high_potential_seeds": high_potential,
            "small_lab_signals": small_labs,
            "collaborator_links": collab_count,
        },
        "items": items,
        "disclosure": (
            "Simulated external trigger events (Synthetic Signal Demo) for fictional accounts. "
            "Seed & Grow score (0-100) is a business heuristic, not a guaranteed growth probability."
        ),
    }


@app.get("/api/v1/signals/nih")
def explore_nih_grants(
    q: str = Query(..., min_length=2, max_length=80),
    min_amount: int = Query(default=100_000, ge=0, le=50_000_000),
    limit: int = Query(default=8, ge=1, le=10),
) -> dict[str, Any]:
    """Live read-only search against the official free NIH RePORTER v2 API."""
    import httpx

    try:
        return search_nih_grants(query=q, min_amount=min_amount, limit=limit)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc
    except httpx.HTTPError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="NIH RePORTER API is temporarily unavailable or timed out. Please retry shortly.",
        ) from exc
