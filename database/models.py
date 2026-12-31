"""Normalized SQLAlchemy 2.0 ORM models for SalesPulse.

Key design guarantees:
- Strict dataset isolation via ``dataset_version_id`` across business & ML tables.
- Monetary values use exact ``NUMERIC`` types (USD for synthetic, GBP for UCI).
- Restricted simulation ground truth resides in a separate schema ``sim_truth``
  (when using PostgreSQL) so production queries and demo exporters cannot
  accidentally join or expose it.
"""

from __future__ import annotations

from datetime import date, datetime
from decimal import Decimal
from typing import Any

from sqlalchemy import (
    JSON,
    Boolean,
    Date,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    MetaData,
    Numeric,
    String,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column

NAMING_CONVENTION = {
    "ix": "ix_%(column_0_label)s",
    "uq": "uq_%(table_name)s_%(column_0_name)s",
    "ck": "ck_%(table_name)s_%(constraint_name)s",
    "fk": "fk_%(table_name)s_%(column_0_name)s_%(referred_table_name)s",
    "pk": "pk_%(table_name)s",
}


class Base(DeclarativeBase):
    """Primary metadata base for SalesPulse application tables."""

    metadata = MetaData(naming_convention=NAMING_CONVENTION)


class SimTruthBase(DeclarativeBase):
    """Isolated metadata base for restricted synthetic simulation ground truth."""

    metadata = MetaData(schema="sim_truth", naming_convention=NAMING_CONVENTION)


class TimestampMixin:
    """Standard creation and update timestamps."""

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False
    )


# ---------------------------------------------------------------------------
# Data Lineage & Versioning
# ---------------------------------------------------------------------------


class DataSource(Base, TimestampMixin):
    __tablename__ = "data_sources"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    code: Mapped[str] = mapped_column(String(64), unique=True, nullable=False)
    name: Mapped[str] = mapped_column(String(160), nullable=False)
    source_type: Mapped[str] = mapped_column(String(32), nullable=False)  # synthetic | public
    currency: Mapped[str] = mapped_column(String(3), nullable=False)  # USD | GBP
    source_url: Mapped[str | None] = mapped_column(String(512))
    license_name: Mapped[str | None] = mapped_column(String(160))
    description: Mapped[str | None] = mapped_column(Text)


class DatasetVersion(Base, TimestampMixin):
    __tablename__ = "dataset_versions"
    __table_args__ = (UniqueConstraint("data_source_id", "version", name="uq_ds_version"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    data_source_id: Mapped[int] = mapped_column(ForeignKey("data_sources.id"), nullable=False)
    version: Mapped[str] = mapped_column(String(64), nullable=False)
    period_start: Mapped[date] = mapped_column(Date, nullable=False)
    period_end: Mapped[date] = mapped_column(Date, nullable=False)
    reference_date: Mapped[date] = mapped_column(Date, nullable=False)
    file_checksum: Mapped[str | None] = mapped_column(String(128))
    row_count: Mapped[int | None] = mapped_column(Integer)
    status: Mapped[str] = mapped_column(String(32), default="active", nullable=False)
    notes: Mapped[str | None] = mapped_column(Text)


class IngestionRun(Base, TimestampMixin):
    __tablename__ = "ingestion_runs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    dataset_version_id: Mapped[int] = mapped_column(ForeignKey("dataset_versions.id"), nullable=False)
    pipeline_name: Mapped[str] = mapped_column(String(128), nullable=False)
    status: Mapped[str] = mapped_column(String(32), nullable=False)  # running | succeeded | failed
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    records_read: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    records_loaded: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    records_rejected: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    error_message: Mapped[str | None] = mapped_column(Text)


class DataQualityCheck(Base, TimestampMixin):
    __tablename__ = "data_quality_checks"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    ingestion_run_id: Mapped[int | None] = mapped_column(ForeignKey("ingestion_runs.id"))
    dataset_version_id: Mapped[int] = mapped_column(ForeignKey("dataset_versions.id"), nullable=False)
    check_name: Mapped[str] = mapped_column(String(128), nullable=False)
    severity: Mapped[str] = mapped_column(String(16), nullable=False)  # info | warning | error
    passed: Mapped[bool] = mapped_column(Boolean, nullable=False)
    metric_value: Mapped[str | None] = mapped_column(String(128))
    details_json: Mapped[dict[str, Any] | None] = mapped_column(JSON)


# ---------------------------------------------------------------------------
# Identity, Roles & Sales Representatives
# ---------------------------------------------------------------------------


class Role(Base):
    __tablename__ = "roles"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    code: Mapped[str] = mapped_column(String(32), unique=True, nullable=False)
    name: Mapped[str] = mapped_column(String(80), nullable=False)


class SalesRep(Base, TimestampMixin):
    __tablename__ = "sales_reps"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    rep_code: Mapped[str] = mapped_column(String(32), unique=True, nullable=False)
    full_name: Mapped[str] = mapped_column(String(120), nullable=False)
    email: Mapped[str] = mapped_column(String(180), unique=True, nullable=False)
    specialization: Mapped[str] = mapped_column(String(160), nullable=False)
    bio: Mapped[str | None] = mapped_column(Text)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)


class User(Base, TimestampMixin):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    email: Mapped[str] = mapped_column(String(180), unique=True, nullable=False)
    full_name: Mapped[str] = mapped_column(String(120), nullable=False)
    password_hash: Mapped[str] = mapped_column(String(256), nullable=False)
    role_id: Mapped[int] = mapped_column(ForeignKey("roles.id"), nullable=False)
    sales_rep_id: Mapped[int | None] = mapped_column(ForeignKey("sales_reps.id"))
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)


# ---------------------------------------------------------------------------
# Core Commercial Entities
# ---------------------------------------------------------------------------


class Industry(Base):
    __tablename__ = "industries"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    code: Mapped[str] = mapped_column(String(64), unique=True, nullable=False)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    description: Mapped[str | None] = mapped_column(Text)


class Region(Base):
    __tablename__ = "regions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    code: Mapped[str] = mapped_column(String(16), unique=True, nullable=False)
    name: Mapped[str] = mapped_column(String(80), nullable=False)


class Customer(Base, TimestampMixin):
    __tablename__ = "customers"
    __table_args__ = (
        UniqueConstraint("dataset_version_id", "customer_code", name="uq_customer_ds_code"),
        Index("ix_customers_ds_industry", "dataset_version_id", "industry_id"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    dataset_version_id: Mapped[int] = mapped_column(ForeignKey("dataset_versions.id"), nullable=False)
    customer_code: Mapped[str] = mapped_column(String(64), nullable=False)
    company_name: Mapped[str] = mapped_column(String(200), nullable=False)
    industry_id: Mapped[int | None] = mapped_column(ForeignKey("industries.id"))
    region_id: Mapped[int | None] = mapped_column(ForeignKey("regions.id"))
    country: Mapped[str] = mapped_column(String(80), default="United States", nullable=False)
    org_size: Mapped[str | None] = mapped_column(String(32))  # Small | Mid-Market | Enterprise
    account_created_date: Mapped[date | None] = mapped_column(Date)
    status: Mapped[str] = mapped_column(String(32), default="active", nullable=False)


class RepAssignment(Base, TimestampMixin):
    __tablename__ = "rep_assignments"
    __table_args__ = (
        UniqueConstraint("customer_id", "is_active", name="uq_active_customer_assignment"),
        Index("ix_rep_assignments_rep_active", "sales_rep_id", "is_active"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    customer_id: Mapped[int] = mapped_column(ForeignKey("customers.id"), nullable=False)
    sales_rep_id: Mapped[int] = mapped_column(ForeignKey("sales_reps.id"), nullable=False)
    assigned_date: Mapped[date] = mapped_column(Date, nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)


class ProductCategory(Base):
    __tablename__ = "product_categories"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    code: Mapped[str] = mapped_column(String(64), unique=True, nullable=False)
    name: Mapped[str] = mapped_column(String(120), nullable=False)


class Product(Base, TimestampMixin):
    __tablename__ = "products"
    __table_args__ = (
        UniqueConstraint("dataset_version_id", "sku", name="uq_product_ds_sku"),
        Index("ix_products_ds_category", "dataset_version_id", "category_id"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    dataset_version_id: Mapped[int] = mapped_column(ForeignKey("dataset_versions.id"), nullable=False)
    sku: Mapped[str] = mapped_column(String(64), nullable=False)
    name: Mapped[str] = mapped_column(String(240), nullable=False)
    description: Mapped[str | None] = mapped_column(Text)
    category_id: Mapped[int | None] = mapped_column(ForeignKey("product_categories.id"))
    subcategory: Mapped[str | None] = mapped_column(String(120))
    list_price: Mapped[Decimal | None] = mapped_column(Numeric(12, 4))
    unit_cost: Mapped[Decimal | None] = mapped_column(Numeric(12, 4))
    gross_margin_pct: Mapped[Decimal | None] = mapped_column(Numeric(6, 4))
    currency: Mapped[str] = mapped_column(String(3), nullable=False)
    is_consumable: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    is_available: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    is_non_merchandise: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    market_applications: Mapped[str | None] = mapped_column(String(240))


class SalesOrder(Base, TimestampMixin):
    __tablename__ = "sales_orders"
    __table_args__ = (
        UniqueConstraint("dataset_version_id", "order_code", name="uq_order_ds_code"),
        Index("ix_orders_ds_cust_date", "dataset_version_id", "customer_id", "order_date"),
        Index("ix_orders_ds_date", "dataset_version_id", "order_date"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    dataset_version_id: Mapped[int] = mapped_column(ForeignKey("dataset_versions.id"), nullable=False)
    order_code: Mapped[str] = mapped_column(String(64), nullable=False)
    customer_id: Mapped[int | None] = mapped_column(ForeignKey("customers.id"))
    order_date: Mapped[date] = mapped_column(Date, nullable=False)
    order_timestamp: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    status: Mapped[str] = mapped_column(String(32), nullable=False)  # completed | cancelled | returned
    is_cancellation: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    currency: Mapped[str] = mapped_column(String(3), nullable=False)
    gross_sales: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False)
    discount_amount: Mapped[Decimal] = mapped_column(Numeric(14, 2), default=Decimal("0.00"))
    net_sales: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False)
    total_cost: Mapped[Decimal | None] = mapped_column(Numeric(14, 2))
    delivery_status: Mapped[str | None] = mapped_column(String(32))
    country: Mapped[str | None] = mapped_column(String(80))


class OrderLineItem(Base):
    __tablename__ = "order_line_items"
    __table_args__ = (
        UniqueConstraint("dataset_version_id", "line_code", name="uq_line_ds_code"),
        Index("ix_lines_order_id", "sales_order_id"),
        Index("ix_lines_cust_prod", "customer_id", "product_id"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    dataset_version_id: Mapped[int] = mapped_column(ForeignKey("dataset_versions.id"), nullable=False)
    line_code: Mapped[str] = mapped_column(String(80), nullable=False)
    sales_order_id: Mapped[int] = mapped_column(ForeignKey("sales_orders.id"), nullable=False)
    customer_id: Mapped[int | None] = mapped_column(ForeignKey("customers.id"))
    product_id: Mapped[int] = mapped_column(ForeignKey("products.id"), nullable=False)
    quantity: Mapped[int] = mapped_column(Integer, nullable=False)
    unit_price: Mapped[Decimal] = mapped_column(Numeric(12, 4), nullable=False)
    discount_pct: Mapped[Decimal] = mapped_column(Numeric(6, 4), default=Decimal("0.0000"))
    gross_sales: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False)
    net_sales: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False)
    unit_cost: Mapped[Decimal | None] = mapped_column(Numeric(12, 4))
    is_return: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    original_line_code: Mapped[str | None] = mapped_column(String(80))


# ---------------------------------------------------------------------------
# Feature Snapshots & Model Registry
# ---------------------------------------------------------------------------


class ModelVersion(Base, TimestampMixin):
    __tablename__ = "model_versions"
    __table_args__ = (
        UniqueConstraint("dataset_version_id", "module_name", "version", name="uq_model_ver"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    dataset_version_id: Mapped[int] = mapped_column(ForeignKey("dataset_versions.id"), nullable=False)
    module_name: Mapped[str] = mapped_column(String(64), nullable=False)
    algorithm: Mapped[str] = mapped_column(String(80), nullable=False)
    version: Mapped[str] = mapped_column(String(64), nullable=False)
    is_baseline: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    is_selected: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    reference_date: Mapped[date] = mapped_column(Date, nullable=False)
    train_period: Mapped[str | None] = mapped_column(String(120))
    val_period: Mapped[str | None] = mapped_column(String(120))
    test_period: Mapped[str | None] = mapped_column(String(120))
    horizon_days: Mapped[int | None] = mapped_column(Integer)
    hyperparameters_json: Mapped[dict[str, Any] | None] = mapped_column(JSON)
    artifact_path: Mapped[str | None] = mapped_column(String(256))
    notes: Mapped[str | None] = mapped_column(Text)


class ModelEvaluation(Base, TimestampMixin):
    __tablename__ = "model_evaluations"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    model_version_id: Mapped[int] = mapped_column(ForeignKey("model_versions.id"), nullable=False)
    split_name: Mapped[str] = mapped_column(String(32), nullable=False)  # train | val | test | backtest
    sample_size: Mapped[int] = mapped_column(Integer, nullable=False)
    metrics_json: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False)
    calibration_json: Mapped[dict[str, Any] | None] = mapped_column(JSON)
    limitations: Mapped[str | None] = mapped_column(Text)


class CustomerSegment(Base, TimestampMixin):
    __tablename__ = "customer_segments"
    __table_args__ = (
        UniqueConstraint("dataset_version_id", "customer_id", "reference_date", name="uq_cust_seg"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    dataset_version_id: Mapped[int] = mapped_column(ForeignKey("dataset_versions.id"), nullable=False)
    model_version_id: Mapped[int] = mapped_column(ForeignKey("model_versions.id"), nullable=False)
    customer_id: Mapped[int] = mapped_column(ForeignKey("customers.id"), nullable=False)
    reference_date: Mapped[date] = mapped_column(Date, nullable=False)
    segment_label: Mapped[str] = mapped_column(String(80), nullable=False)
    recency_days: Mapped[int] = mapped_column(Integer, nullable=False)
    frequency_events: Mapped[int] = mapped_column(Integer, nullable=False)
    monetary_value: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False)
    rfm_score: Mapped[str] = mapped_column(String(16), nullable=False)
    cluster_id: Mapped[int | None] = mapped_column(Integer)
    explanation: Mapped[str | None] = mapped_column(Text)


class ReorderPrediction(Base, TimestampMixin):
    __tablename__ = "reorder_predictions"
    __table_args__ = (
        Index("ix_reorder_ds_cust_status", "dataset_version_id", "customer_id", "contact_status"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    dataset_version_id: Mapped[int] = mapped_column(ForeignKey("dataset_versions.id"), nullable=False)
    model_version_id: Mapped[int] = mapped_column(ForeignKey("model_versions.id"), nullable=False)
    customer_id: Mapped[int] = mapped_column(ForeignKey("customers.id"), nullable=False)
    product_id: Mapped[int] = mapped_column(ForeignKey("products.id"), nullable=False)
    reference_date: Mapped[date] = mapped_column(Date, nullable=False)
    last_purchase_date: Mapped[date] = mapped_column(Date, nullable=False)
    event_count: Mapped[int] = mapped_column(Integer, nullable=False)
    days_since_last: Mapped[int] = mapped_column(Integer, nullable=False)
    median_interval_days: Mapped[float | None] = mapped_column(Float)
    predicted_interval_days: Mapped[float | None] = mapped_column(Float)
    expected_reorder_date: Mapped[date | None] = mapped_column(Date)
    days_until_reorder: Mapped[float | None] = mapped_column(Float)
    cycle_progress: Mapped[float | None] = mapped_column(Float)
    reorder_prob_30d: Mapped[float | None] = mapped_column(Float)
    interval_lower_days: Mapped[float | None] = mapped_column(Float)
    interval_upper_days: Mapped[float | None] = mapped_column(Float)
    frequency_class: Mapped[str] = mapped_column(String(32), nullable=False)
    contact_status: Mapped[str] = mapped_column(String(32), nullable=False)
    explanation: Mapped[str] = mapped_column(Text, nullable=False)
    evidence_json: Mapped[dict[str, Any] | None] = mapped_column(JSON)


class InactivityPrediction(Base, TimestampMixin):
    __tablename__ = "inactivity_predictions"
    __table_args__ = (
        UniqueConstraint("dataset_version_id", "customer_id", "reference_date", name="uq_inactivity_pred"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    dataset_version_id: Mapped[int] = mapped_column(ForeignKey("dataset_versions.id"), nullable=False)
    model_version_id: Mapped[int] = mapped_column(ForeignKey("model_versions.id"), nullable=False)
    customer_id: Mapped[int] = mapped_column(ForeignKey("customers.id"), nullable=False)
    reference_date: Mapped[date] = mapped_column(Date, nullable=False)
    horizon_days: Mapped[int] = mapped_column(Integer, nullable=False)
    inactivity_prob: Mapped[float] = mapped_column(Float, nullable=False)
    risk_tier: Mapped[str] = mapped_column(String(24), nullable=False)  # Low | Medium | High | Critical
    explanation: Mapped[str] = mapped_column(Text, nullable=False)
    shap_json: Mapped[list[dict[str, Any]] | None] = mapped_column(JSON)


class AnomalyAlert(Base, TimestampMixin):
    __tablename__ = "anomaly_alerts"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    dataset_version_id: Mapped[int] = mapped_column(ForeignKey("dataset_versions.id"), nullable=False)
    model_version_id: Mapped[int] = mapped_column(ForeignKey("model_versions.id"), nullable=False)
    customer_id: Mapped[int] = mapped_column(ForeignKey("customers.id"), nullable=False)
    product_id: Mapped[int | None] = mapped_column(ForeignKey("products.id"))
    reference_date: Mapped[date] = mapped_column(Date, nullable=False)
    anomaly_type: Mapped[str] = mapped_column(String(64), nullable=False)
    direction: Mapped[str] = mapped_column(String(16), nullable=False)  # positive | negative
    severity: Mapped[str] = mapped_column(String(16), nullable=False)  # low | medium | high
    observed_value: Mapped[float] = mapped_column(Float, nullable=False)
    expected_value: Mapped[float] = mapped_column(Float, nullable=False)
    deviation_score: Mapped[float] = mapped_column(Float, nullable=False)
    explanation: Mapped[str] = mapped_column(Text, nullable=False)
    evidence_json: Mapped[dict[str, Any] | None] = mapped_column(JSON)


class AssociationRule(Base, TimestampMixin):
    __tablename__ = "association_rules"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    dataset_version_id: Mapped[int] = mapped_column(ForeignKey("dataset_versions.id"), nullable=False)
    model_version_id: Mapped[int] = mapped_column(ForeignKey("model_versions.id"), nullable=False)
    industry_id: Mapped[int | None] = mapped_column(ForeignKey("industries.id"))
    antecedent_product_id: Mapped[int] = mapped_column(ForeignKey("products.id"), nullable=False)
    consequent_product_id: Mapped[int] = mapped_column(ForeignKey("products.id"), nullable=False)
    support: Mapped[float] = mapped_column(Float, nullable=False)
    confidence: Mapped[float] = mapped_column(Float, nullable=False)
    lift: Mapped[float] = mapped_column(Float, nullable=False)
    support_count: Mapped[int] = mapped_column(Integer, nullable=False)
    stability_score: Mapped[float | None] = mapped_column(Float)


class ProductRecommendation(Base, TimestampMixin):
    __tablename__ = "product_recommendations"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    dataset_version_id: Mapped[int] = mapped_column(ForeignKey("dataset_versions.id"), nullable=False)
    model_version_id: Mapped[int] = mapped_column(ForeignKey("model_versions.id"), nullable=False)
    customer_id: Mapped[int] = mapped_column(ForeignKey("customers.id"), nullable=False)
    originating_product_id: Mapped[int | None] = mapped_column(ForeignKey("products.id"))
    recommended_product_id: Mapped[int] = mapped_column(ForeignKey("products.id"), nullable=False)
    rec_type: Mapped[str] = mapped_column(String(32), nullable=False)  # cross_sell | replenishment
    rank: Mapped[int] = mapped_column(Integer, nullable=False)
    score: Mapped[float] = mapped_column(Float, nullable=False)
    score_type: Mapped[str] = mapped_column(String(32), nullable=False)  # similarity | rule_lift | hybrid
    explanation: Mapped[str] = mapped_column(Text, nullable=False)
    evidence_json: Mapped[dict[str, Any] | None] = mapped_column(JSON)


# ---------------------------------------------------------------------------
# Next-Best-Action & Operations
# ---------------------------------------------------------------------------


class SalesAction(Base, TimestampMixin):
    __tablename__ = "sales_actions"
    __table_args__ = (
        Index("ix_actions_rep_status", "sales_rep_id", "status"),
        Index("ix_actions_priority", "sales_rep_id", "priority_score"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    action_code: Mapped[str] = mapped_column(String(64), unique=True, nullable=False)
    dataset_version_id: Mapped[int] = mapped_column(ForeignKey("dataset_versions.id"), nullable=False)
    sales_rep_id: Mapped[int] = mapped_column(ForeignKey("sales_reps.id"), nullable=False)
    customer_id: Mapped[int] = mapped_column(ForeignKey("customers.id"), nullable=False)
    product_id: Mapped[int | None] = mapped_column(ForeignKey("products.id"))
    related_product_id: Mapped[int | None] = mapped_column(ForeignKey("products.id"))
    action_category: Mapped[str] = mapped_column(String(48), nullable=False)
    contact_status: Mapped[str] = mapped_column(String(32), nullable=False)
    recommended_action: Mapped[str] = mapped_column(String(240), nullable=False)
    priority_score: Mapped[float] = mapped_column(Float, nullable=False)
    priority_tier: Mapped[str] = mapped_column(String(16), nullable=False)  # Critical | High | Medium | Low
    historical_net_sales: Mapped[Decimal] = mapped_column(Numeric(14, 2), default=Decimal("0.00"))
    estimated_value: Mapped[Decimal | None] = mapped_column(Numeric(14, 2))
    reference_date: Mapped[date] = mapped_column(Date, nullable=False)
    model_version: Mapped[str] = mapped_column(String(64), nullable=False)
    status: Mapped[str] = mapped_column(String(24), default="New", nullable=False)
    explanation: Mapped[str] = mapped_column(Text, nullable=False)
    evidence_json: Mapped[dict[str, Any] | None] = mapped_column(JSON)


class ActionHistory(Base):
    __tablename__ = "action_history"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    sales_action_id: Mapped[int] = mapped_column(ForeignKey("sales_actions.id"), nullable=False)
    actor_email: Mapped[str] = mapped_column(String(180), nullable=False)
    previous_status: Mapped[str | None] = mapped_column(String(24))
    new_status: Mapped[str] = mapped_column(String(24), nullable=False)
    note: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class RepNote(Base, TimestampMixin):
    __tablename__ = "rep_notes"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    sales_rep_id: Mapped[int] = mapped_column(ForeignKey("sales_reps.id"), nullable=False)
    customer_id: Mapped[int] = mapped_column(ForeignKey("customers.id"), nullable=False)
    sales_action_id: Mapped[int | None] = mapped_column(ForeignKey("sales_actions.id"))
    body: Mapped[str] = mapped_column(Text, nullable=False)


class AuditLog(Base):
    __tablename__ = "audit_logs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    actor: Mapped[str] = mapped_column(String(180), nullable=False)
    action: Mapped[str] = mapped_column(String(80), nullable=False)
    entity_type: Mapped[str | None] = mapped_column(String(64))
    entity_id: Mapped[str | None] = mapped_column(String(64))
    details_json: Mapped[dict[str, Any] | None] = mapped_column(JSON)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class AppSetting(Base, TimestampMixin):
    __tablename__ = "app_settings"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    key: Mapped[str] = mapped_column(String(120), unique=True, nullable=False)
    value_json: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False)
    description: Mapped[str | None] = mapped_column(Text)


# ---------------------------------------------------------------------------
# Phase 8 — External Signals, Collaborator Network & Seed-and-Grow
# ---------------------------------------------------------------------------


class ExternalSignal(Base, TimestampMixin):
    """Simulated external trigger events (grants, funding, expansions, milestones).

    Strictly labeled as ``is_synthetic=True`` when generated for the demo portfolio;
    real NIH RePORTER queries are fetched live and NEVER mixed into fictional accounts.
    """

    __tablename__ = "external_signals"
    __table_args__ = (
        UniqueConstraint("dataset_version_id", "signal_code", name="uq_signal_ds_code"),
        Index("ix_signals_cust_date", "customer_id", "signal_date"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    signal_code: Mapped[str] = mapped_column(String(64), nullable=False)
    dataset_version_id: Mapped[int] = mapped_column(ForeignKey("dataset_versions.id"), nullable=False)
    customer_id: Mapped[int] = mapped_column(ForeignKey("customers.id"), nullable=False)
    signal_type: Mapped[str] = mapped_column(String(48), nullable=False)
    headline: Mapped[str] = mapped_column(String(280), nullable=False)
    summary: Mapped[str] = mapped_column(Text, nullable=False)
    source_name: Mapped[str] = mapped_column(String(120), nullable=False)
    signal_date: Mapped[date] = mapped_column(Date, nullable=False)
    award_amount_usd: Mapped[Decimal | None] = mapped_column(Numeric(14, 2))
    matched_categories_json: Mapped[list[dict[str, Any]]] = mapped_column(JSON, nullable=False)
    recommended_skus_json: Mapped[list[dict[str, Any]]] = mapped_column(JSON, nullable=False)
    seed_and_grow_score: Mapped[float] = mapped_column(Float, nullable=False)
    seed_and_grow_tier: Mapped[str] = mapped_column(String(32), nullable=False)
    score_components_json: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False)
    is_synthetic: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)


class CustomerCollaborator(Base, TimestampMixin):
    """Partner / co-PI / spinout links connecting grant winners to collaborating accounts."""

    __tablename__ = "customer_collaborators"
    __table_args__ = (
        UniqueConstraint(
            "dataset_version_id",
            "lead_customer_id",
            "collaborator_customer_id",
            name="uq_collab_pair",
        ),
        Index("ix_collab_lead", "lead_customer_id"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    dataset_version_id: Mapped[int] = mapped_column(ForeignKey("dataset_versions.id"), nullable=False)
    lead_customer_id: Mapped[int] = mapped_column(ForeignKey("customers.id"), nullable=False)
    collaborator_customer_id: Mapped[int] = mapped_column(ForeignKey("customers.id"), nullable=False)
    relationship_type: Mapped[str] = mapped_column(String(48), nullable=False)
    shared_program_title: Mapped[str] = mapped_column(String(240), nullable=False)


# ---------------------------------------------------------------------------
# Restricted Synthetic Ground Truth (Separate Schema: sim_truth)
# NEVER exported to public demo or used in model feature matrices.
# ---------------------------------------------------------------------------


class SimulationGroundTruth(SimTruthBase):
    __tablename__ = "customer_events"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    dataset_version_id: Mapped[int] = mapped_column(Integer, nullable=False, index=True)
    customer_code: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    latent_cadence: Mapped[str] = mapped_column(String(32), nullable=False)
    latent_growth_rate: Mapped[float] = mapped_column(Float, nullable=False)
    behavior_event_type: Mapped[str | None] = mapped_column(String(48))  # growth | decline | inactive | delay | none
    transition_date: Mapped[date | None] = mapped_column(Date)
    parameters_json: Mapped[dict[str, Any] | None] = mapped_column(JSON)
