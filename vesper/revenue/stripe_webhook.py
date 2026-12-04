"""Stripe webhook verification and deal close.

Payment Links must be opened with ?client_reference_id=<opportunity_id>.
Only a verified checkout.session.completed (or async_payment_succeeded)
with payment_status paid closes the matching opportunity.
"""

from __future__ import annotations

import hashlib
import hmac
import json
import time
from typing import Any, Dict, Optional
from urllib.parse import quote

PAID_EVENT_TYPES = {
    "checkout.session.completed",
    "checkout.session.async_payment_succeeded",
}


class StripeSignatureError(ValueError):
    pass


def checkout_url_for(base_url: str, opportunity_id: str) -> str:
    if not base_url:
        return base_url
    sep = "&" if "?" in base_url else "?"
    return f"{base_url}{sep}client_reference_id={quote(opportunity_id)}"


def verify_stripe_signature(
    payload: bytes,
    header: str,
    secret: str,
    *,
    tolerance_s: int = 300,
    now: Optional[int] = None,
) -> None:
    if not secret:
        raise StripeSignatureError("webhook secret is not configured")
    if not header:
        raise StripeSignatureError("missing Stripe-Signature header")
    parts: Dict[str, list[str]] = {}
    for item in header.split(","):
        if "=" not in item:
            continue
        key, value = item.split("=", 1)
        parts.setdefault(key.strip(), []).append(value.strip())
    timestamps = parts.get("t") or []
    signatures = parts.get("v1") or []
    if not timestamps or not signatures:
        raise StripeSignatureError("Stripe-Signature is missing t or v1")
    try:
        timestamp = int(timestamps[0])
    except ValueError as exc:
        raise StripeSignatureError("invalid timestamp") from exc
    current = int(time.time() if now is None else now)
    if abs(current - timestamp) > tolerance_s:
        raise StripeSignatureError("timestamp outside tolerance")
    signed = f"{timestamp}.".encode() + payload
    expected = hmac.new(secret.encode(), signed, hashlib.sha256).hexdigest()
    if not any(hmac.compare_digest(expected, sig) for sig in signatures):
        raise StripeSignatureError("signature mismatch")


def apply_stripe_event(swarm: Any, event: Dict[str, Any]) -> Dict[str, Any]:
    event_id = str(event.get("id") or "")
    if not event_id:
        raise ValueError("stripe event is missing id")
    if swarm.stripe_event_seen(event_id):
        return {"status": "duplicate", "event_id": event_id}

    event_type = str(event.get("type") or "")
    obj = (event.get("data") or {}).get("object") or {}
    if event_type not in PAID_EVENT_TYPES:
        swarm.remember_stripe_event(event_id)
        return {"status": "ignored", "event_id": event_id, "type": event_type}

    payment_status = obj.get("payment_status")
    if payment_status not in ("paid", "no_payment_required"):
        swarm.remember_stripe_event(event_id)
        return {
            "status": "unpaid",
            "event_id": event_id,
            "payment_status": payment_status,
        }

    opportunity_id = obj.get("client_reference_id") or (obj.get("metadata") or {}).get(
        "opportunity_id"
    )
    opportunity = swarm.opportunities.get(opportunity_id) if opportunity_id else None
    if opportunity is None:
        swarm.remember_stripe_event(event_id)
        return {
            "status": "unmatched",
            "event_id": event_id,
            "opportunity_id": opportunity_id,
        }

    if opportunity.stage.value == "closed_won":
        swarm.remember_stripe_event(event_id)
        return {
            "status": "already_closed",
            "event_id": event_id,
            "opportunity_id": opportunity_id,
        }

    result = swarm.close_won(opportunity, paid=True)
    swarm.remember_stripe_event(event_id)
    result["stripe_event_id"] = event_id
    result["stripe_type"] = event_type
    return result


def parse_event(payload: bytes) -> Dict[str, Any]:
    data = json.loads(payload.decode())
    if not isinstance(data, dict):
        raise ValueError("stripe event must be an object")
    return data
