"""Push Vesper CRM events to HubSpot (best-effort, never breaks core flow)."""

from __future__ import annotations

import logging
from typing import Any, Dict, Optional

from .hubspot import HubSpotClient, HubSpotConfig, HubSpotError

log = logging.getLogger(__name__)


def _client() -> Optional[HubSpotClient]:
    cfg = HubSpotConfig.from_env()
    if not cfg.enabled:
        return None
    return HubSpotClient(cfg)


def sync_handoff(
    *,
    company_name: str,
    email: str = "",
    decision_maker: str = "",
    industry: str = "",
    lead_id: str = "",
    amount_cents: int = 0,
) -> Dict[str, Any]:
    """Upsert company + contact; create a starter deal."""
    out: Dict[str, Any] = {"enabled": False}
    hs = _client()
    if not hs:
        return out
    out["enabled"] = True
    try:
        company = hs.upsert_company(company_name, industry=industry)
        out["company_id"] = company.get("id")
        out["company_action"] = company.get("_vesper_action")
        if email:
            parts = decision_maker.split() if decision_maker else []
            first = parts[0] if parts else ""
            last = " ".join(parts[1:]) if len(parts) > 1 else ""
            contact = hs.upsert_contact(
                email,
                firstname=first,
                lastname=last,
                company=company_name,
                lifecyclestage="lead",
            )
            out["contact_id"] = contact.get("id")
            out["contact_action"] = contact.get("_vesper_action")
            if out.get("contact_id") and out.get("company_id"):
                try:
                    hs.associate(
                        "contacts",
                        str(out["contact_id"]),
                        "companies",
                        str(out["company_id"]),
                        association_type_id=1,
                    )
                    out["associated"] = True
                except HubSpotError as exc:
                    out["associate_error"] = str(exc)
        deal = hs.create_deal_for_vesper(
            dealname=f"{company_name} — Vesper",
            amount_cents=amount_cents or 4900,
            vesper_stage="opportunity",
        )
        out["deal_id"] = deal.get("id")
    except HubSpotError as exc:
        log.warning("hubspot handoff sync failed: %s", exc)
        out["error"] = str(exc)
        out["status_code"] = getattr(exc, "status", None)
    return out


def sync_stage(
    deal_id: str,
    vesper_stage: str,
    *,
    amount_cents: Optional[int] = None,
) -> Dict[str, Any]:
    out: Dict[str, Any] = {"enabled": False}
    if not deal_id:
        out["error"] = "missing deal_id"
        return out
    hs = _client()
    if not hs:
        return out
    out["enabled"] = True
    try:
        res = hs.sync_deal_stage(deal_id, vesper_stage, amount_cents=amount_cents)
        out["deal_id"] = res.get("id", deal_id)
        out["stage"] = vesper_stage
    except HubSpotError as exc:
        log.warning("hubspot stage sync failed: %s", exc)
        out["error"] = str(exc)
        out["status_code"] = getattr(exc, "status", None)
    return out
