"""Live read-only client for the official NIH RePORTER v2 API ($0/mo, no API key).

Endpoint: POST https://api.reporter.nih.gov/v2/projects/search
Strict isolation: returned real public grants are NEVER merged into fictional
synthetic accounts. Includes a 15-minute in-memory TTL cache and 6s timeout.
"""

from __future__ import annotations

import time
from collections import OrderedDict
from typing import Any

import httpx

from recommendation_engine.signal_matcher import match_signal_to_categories

NIH_SEARCH_URL = "https://api.reporter.nih.gov/v2/projects/search"
CACHE_TTL_SECONDS = 900.0  # 15 minutes
MAX_CACHE_ENTRIES = 64
REQUEST_TIMEOUT_SECONDS = 6.0

_NIH_CACHE: OrderedDict[tuple[str, int, int], tuple[float, dict[str, Any]]] = OrderedDict()


def clear_nih_cache() -> None:
    _NIH_CACHE.clear()


def search_nih_grants(
    query: str,
    min_amount: int = 100_000,
    limit: int = 8,
) -> dict[str, Any]:
    """Query live NIH RePORTER v2 active projects and enrich with product-category matches."""
    clean_q = " ".join((query or "").strip().split())[:80]
    if len(clean_q) < 2:
        raise ValueError("Search query must be at least 2 characters.")
    safe_limit = max(1, min(int(limit), 10))
    safe_min = max(0, int(min_amount))

    cache_key = (clean_q.lower(), safe_min, safe_limit)
    now = time.monotonic()
    cached = _NIH_CACHE.get(cache_key)
    if cached and (now - cached[0]) < CACHE_TTL_SECONDS:
        _NIH_CACHE.move_to_end(cache_key)
        payload = dict(cached[1])
        payload["cached"] = True
        return payload

    body: dict[str, Any] = {
        "criteria": {
            "include_active_projects": True,
            "award_amount_range": {"min_amount": safe_min, "max_amount": 50_000_000},
            "advanced_text_search": {
                "operator": "and",
                "search_field": "projecttitle,abstracttext,terms",
                "search_text": clean_q,
            },
        },
        "include_fields": [
            "ApplId",
            "FiscalYear",
            "ProjectNum",
            "ProjectTitle",
            "AbstractText",
            "AwardAmount",
            "Organization",
            "PrincipalInvestigators",
            "AgencyIcAdmin",
        ],
        "offset": 0,
        "limit": safe_limit,
        "sort_field": "award_amount",
        "sort_order": "desc",
    }

    with httpx.Client(timeout=REQUEST_TIMEOUT_SECONDS) as client:
        resp = client.post(NIH_SEARCH_URL, json=body)
        resp.raise_for_status()
        raw = resp.json()

    grants: list[dict[str, Any]] = []
    for item in raw.get("results", []):
        title = str(item.get("project_title") or "Untitled NIH Project")
        abstract = str(item.get("abstract_text") or "")
        appl_id = item.get("appl_id")
        org = item.get("organization") or {}
        pis = [
            str(pi.get("full_name") or "").strip()
            for pi in (item.get("principal_investigators") or [])
            if pi.get("full_name")
        ]
        admin = item.get("agency_ic_admin") or {}
        matched = match_signal_to_categories(f"{title} {abstract}", max_categories=3)
        grants.append(
            {
                "appl_id": appl_id,
                "project_num": str(item.get("project_num") or ""),
                "project_url": f"https://reporter.nih.gov/project-details/{appl_id}" if appl_id else None,
                "title": title,
                "abstract_preview": (abstract[:340] + "…") if len(abstract) > 340 else abstract,
                "award_amount_usd": item.get("award_amount"),
                "fiscal_year": item.get("fiscal_year"),
                "agency": admin.get("abbreviation") or admin.get("name") or "NIH",
                "organization_name": org.get("org_name") or "Unknown Institution",
                "location": ", ".join(p for p in [org.get("org_city"), org.get("org_state")] if p),
                "principal_investigators": pis[:4],
                "matched_categories": matched,
            }
        )

    result: dict[str, Any] = {
        "source": "NIH RePORTER v2 (U.S. Federal Public Record)",
        "query": clean_q,
        "min_amount_usd": safe_min,
        "total_matches": int((raw.get("meta") or {}).get("total", len(grants))),
        "returned": len(grants),
        "cached": False,
        "results": grants,
        "disclosure": (
            "Live public federal grant data strictly isolated from SalesPulse's fictional "
            "synthetic accounts. Product categories are matched transparently via keyword ontology."
        ),
    }

    _NIH_CACHE[cache_key] = (now, result)
    _NIH_CACHE.move_to_end(cache_key)
    while len(_NIH_CACHE) > MAX_CACHE_ENTRIES:
        _NIH_CACHE.popitem(last=False)
    return result
