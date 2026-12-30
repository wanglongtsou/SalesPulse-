"""Centralized session signing, authorization context, and demo action overlays.

Security rule: representative identity (``sales_rep_id``) is derived STRICTLY
from the verified signed session cookie—never from client-supplied query params
or request bodies.
"""

from __future__ import annotations

import secrets
from collections import OrderedDict
from dataclasses import dataclass
from typing import Any

from fastapi import Cookie, Depends, HTTPException, status
from itsdangerous import BadSignature, SignatureExpired, URLSafeTimedSerializer
from sqlalchemy import select
from sqlalchemy.orm import Session

from apps.api.config import Settings, get_settings
from database.models import SalesRep
from database.session import get_db

MAX_SESSION_AGE_SECONDS = 60 * 60 * 24 * 7  # 7 days
MAX_DEMO_OVERLAYS = 1000


@dataclass(frozen=True)
class RequestContext:
    """Verified authorization context attached to every scoped API request."""

    session_id: str
    role: str  # demo_visitor | sales_rep | admin
    sales_rep_id: int
    rep_code: str
    rep_name: str
    is_demo: bool = True


# Isolated per-visitor in-memory overlay for public demo action simulations
_DEMO_ACTION_OVERLAYS: OrderedDict[str, dict[str, dict[str, Any]]] = OrderedDict()


def get_demo_overlay(session_id: str) -> dict[str, dict[str, Any]]:
    if session_id not in _DEMO_ACTION_OVERLAYS:
        return {}
    _DEMO_ACTION_OVERLAYS.move_to_end(session_id)
    return _DEMO_ACTION_OVERLAYS[session_id]


def set_demo_action_state(session_id: str, action_code: str, new_status: str, note: str | None) -> None:
    overlay = _DEMO_ACTION_OVERLAYS.setdefault(session_id, {})
    _DEMO_ACTION_OVERLAYS.move_to_end(session_id)
    while len(_DEMO_ACTION_OVERLAYS) > MAX_DEMO_OVERLAYS:
        _DEMO_ACTION_OVERLAYS.popitem(last=False)
    entry = overlay.get(action_code, {"notes": []})
    entry["status"] = new_status
    if note:
        entry.setdefault("notes", []).append(note)
    overlay[action_code] = entry


def _serializer(settings: Settings) -> URLSafeTimedSerializer:
    return URLSafeTimedSerializer(settings.session_secret_key, salt="salespulse-session-v1")


def create_demo_session_token(rep_code: str, settings: Settings) -> tuple[str, str]:
    """Return (session_id, signed_cookie_token) for a fresh persona session."""
    sid = secrets.token_urlsafe(18)
    payload = {"sid": sid, "role": "demo_visitor", "rep_code": rep_code}
    return sid, _serializer(settings).dumps(payload)


def require_rep_context(
    salespulse_session: str | None = Cookie(default=None),
    settings: Settings = Depends(get_settings),
    db: Session = Depends(get_db),
) -> RequestContext:
    """Resolve verified representative context from the signed session cookie."""
    if not salespulse_session:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="No active representative session. Select a persona first.",
        )
    try:
        data = _serializer(settings).loads(salespulse_session, max_age=MAX_SESSION_AGE_SECONDS)
    except (BadSignature, SignatureExpired) as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired session.",
        ) from exc

    rep_code = str(data.get("rep_code", ""))
    rep = db.scalar(select(SalesRep).where(SalesRep.rep_code == rep_code, SalesRep.is_active.is_(True)))
    if rep is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Assigned representative not found.",
        )

    return RequestContext(
        session_id=str(data.get("sid", "")),
        role=str(data.get("role", "demo_visitor")),
        sales_rep_id=rep.id,
        rep_code=rep.rep_code,
        rep_name=rep.full_name,
        is_demo=(data.get("role") == "demo_visitor"),
    )
