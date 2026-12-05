"""Multi-rail checkout URLs for Vesper Pro.

Stripe remains the default card rail. PayPal and Coinbase are optional
shareable links supplied via env (Payment Links / Commerce), not the
brokerage Coinbase connector.
"""

from __future__ import annotations

import os
from typing import Any, Dict, List
from urllib.parse import quote


STRIPE_DEFAULT = "https://buy.stripe.com/bJe5kEcfQ9qJdB0dmv3Je00"


def payment_options(opportunity_id: str = "") -> List[Dict[str, Any]]:
    options: List[Dict[str, Any]] = []
    stripe = os.getenv("STRIPE_PAYMENT_LINK", STRIPE_DEFAULT)
    if opportunity_id:
        sep = "&" if "?" in stripe else "?"
        stripe = f"{stripe}{sep}client_reference_id={quote(opportunity_id)}"
    options.append(
        {
            "provider": "stripe",
            "label": "Card / Apple Pay (Stripe)",
            "url": stripe,
            "active": True,
        }
    )
    paypal = os.getenv("PAYPAL_PAYMENT_LINK", "").strip()
    options.append(
        {
            "provider": "paypal",
            "label": "PayPal",
            "url": paypal or None,
            "active": bool(paypal),
            "setup": "Create a $49 Payment Link in PayPal Business → Pay & Get Paid, set PAYPAL_PAYMENT_LINK",
        }
    )
    coinbase = os.getenv("COINBASE_PAYMENT_LINK", "").strip()
    options.append(
        {
            "provider": "coinbase",
            "label": "Crypto (Coinbase Commerce / Business)",
            "url": coinbase or None,
            "active": bool(coinbase),
            "setup": "Create a $49 charge or payment link in Coinbase Commerce/Business, set COINBASE_PAYMENT_LINK",
        }
    )
    return options


def active_checkout_urls(opportunity_id: str = "") -> Dict[str, str]:
    return {
        o["provider"]: o["url"]
        for o in payment_options(opportunity_id)
        if o.get("active") and o.get("url")
    }
