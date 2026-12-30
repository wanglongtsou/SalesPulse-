"""Pydantic v2 response/request schemas for SalesPulse API."""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel, Field


class PersonaOut(BaseModel):
    rep_code: str
    name: str
    specialization: str
    bio: str | None = None
    assigned_customers: int


class DemoSessionRequest(BaseModel):
    rep_code: str = Field(..., min_length=2, max_length=32)


class MeOut(BaseModel):
    session_id: str
    role: str
    rep_code: str
    rep_name: str
    specialization: str
    is_demo: bool
    dataset_label: str = "Synthetic Life Sciences (USD)"


class ActionStatusUpdate(BaseModel):
    status: str = Field(
        ...,
        pattern="^(New|Acknowledged|Scheduled|In progress|Completed|Deferred|Dismissed)$",
    )
    note: str | None = Field(default=None, max_length=1000)


class PaginatedResponse(BaseModel):
    items: list[dict[str, Any]]
    total: int
    page: int
    page_size: int
