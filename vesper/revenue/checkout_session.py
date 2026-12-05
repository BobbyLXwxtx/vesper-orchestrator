"""Create a Stripe Checkout Session for one opportunity.

Uses the REST API so the runtime does not depend on the Stripe SDK.
If STRIPE_SECRET_KEY is unset, callers keep the payment link.
"""

from __future__ import annotations

import json
import os
from typing import Any, Callable, Dict, Optional
from urllib.error import HTTPError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

SESSION_URL = "https://api.stripe.com/v1/checkout/sessions"

# Public price id for Vesper Pro ($49/mo USD) — not a secret.
DEFAULT_PRICE_ID = "price_1Uh9JdL83q6DGTNu8n0BRF0H"


class CheckoutError(RuntimeError):
    pass


def session_form(
    *,
    price_id: str,
    opportunity_id: str,
    success_url: str,
    cancel_url: str,
) -> str:
    if not price_id or not opportunity_id or not success_url or not cancel_url:
        raise CheckoutError("price, opportunity, success_url, and cancel_url are required")
    return urlencode(
        {
            "mode": "subscription",
            "line_items[0][price]": price_id,
            "line_items[0][quantity]": "1",
            "success_url": success_url,
            "cancel_url": cancel_url,
            "client_reference_id": opportunity_id,
            "metadata[opportunity_id]": opportunity_id,
        }
    )


def _post(secret: str, body: str) -> Dict[str, Any]:
    request = Request(
        SESSION_URL,
        data=body.encode(),
        method="POST",
        headers={
            "Authorization": f"Bearer {secret}",
            "Content-Type": "application/x-www-form-urlencoded",
        },
    )
    try:
        with urlopen(request, timeout=20) as response:
            return json.loads(response.read().decode())
    except HTTPError as exc:
        detail = exc.read().decode(errors="replace")[:500]
        raise CheckoutError(f"stripe {exc.code}: {detail}") from exc


def create_checkout_session(
    *,
    opportunity_id: str,
    secret: Optional[str] = None,
    price_id: Optional[str] = None,
    success_url: Optional[str] = None,
    cancel_url: Optional[str] = None,
    poster: Optional[Callable[[str, str], Dict[str, Any]]] = None,
) -> Dict[str, Any]:
    secret = secret if secret is not None else os.getenv("STRIPE_SECRET_KEY", "")
    price_id = (
        price_id
        if price_id is not None
        else os.getenv("STRIPE_PRICE_ID", DEFAULT_PRICE_ID)
    )
    success_url = success_url or os.getenv(
        "CHECKOUT_SUCCESS_URL",
        "https://bobbylxwxtx.github.io/vesper-landing/?checkout=success&session_id={CHECKOUT_SESSION_ID}",
    )
    cancel_url = cancel_url or os.getenv(
        "CHECKOUT_CANCEL_URL",
        "https://bobbylxwxtx.github.io/vesper-landing/?checkout=cancel",
    )
    if not secret:
        raise CheckoutError("STRIPE_SECRET_KEY is required")
    if not price_id:
        raise CheckoutError("STRIPE_PRICE_ID is required")
    body = session_form(
        price_id=price_id,
        opportunity_id=opportunity_id,
        success_url=success_url,
        cancel_url=cancel_url,
    )
    payload = (poster or _post)(secret, body)
    url = payload.get("url")
    if not url:
        raise CheckoutError("stripe response did not include a url")
    return {
        "id": payload.get("id"),
        "url": url,
        "mode": "checkout_session",
        "opportunity_id": opportunity_id,
    }
