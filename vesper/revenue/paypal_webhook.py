"""PayPal webhook CRC32 + RSA signature verification.

Self-verification (preferred by PayPal):

  message = "{transmission_id}|{transmission_time}|{webhook_id}|{crc32}"

where crc32 is the decimal CRC32 of the *raw* HTTP body. The signature in
paypal-transmission-sig is verified with the cert from paypal-cert-url
(host allowlisted to PayPal).
"""

from __future__ import annotations

import base64
import json
import zlib
from typing import Any, Dict, Optional, Sequence
from urllib.parse import urlparse
from urllib.request import urlopen

from cryptography import x509
from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.asymmetric import padding
from cryptography.hazmat.primitives.asymmetric.rsa import RSAPublicKey

# Hosts allowed for PAYPAL-CERT-URL (prevents attacker-supplied certs).
DEFAULT_CERT_HOSTS = (
    "api.paypal.com",
    "api.sandbox.paypal.com",
    "api-m.paypal.com",
    "api-m.sandbox.paypal.com",
)

PAID_EVENT_TYPES = {
    "INVOICING.INVOICE.PAID",
    "PAYMENT.CAPTURE.COMPLETED",
    "CHECKOUT.ORDER.COMPLETED",
}


class PayPalSignatureError(ValueError):
    pass


def crc32_decimal(payload: bytes) -> int:
    """CRC32 of raw body as an unsigned decimal integer (PayPal form)."""
    return zlib.crc32(payload) & 0xFFFFFFFF


def signed_message(
    *,
    transmission_id: str,
    transmission_time: str,
    webhook_id: str,
    payload: bytes,
) -> str:
    if not transmission_id or not transmission_time or not webhook_id:
        raise PayPalSignatureError("missing transmission id, time, or webhook id")
    return (
        f"{transmission_id}|{transmission_time}|{webhook_id}|"
        f"{crc32_decimal(payload)}"
    )


def cert_url_allowed(
    cert_url: str,
    *,
    allowed_hosts: Sequence[str] = DEFAULT_CERT_HOSTS,
) -> bool:
    try:
        parsed = urlparse(cert_url)
    except Exception:
        return False
    if parsed.scheme != "https":
        return False
    host = (parsed.hostname or "").lower()
    return host in {h.lower() for h in allowed_hosts}


def load_public_key_from_pem(pem: bytes) -> RSAPublicKey:
    cert = x509.load_pem_x509_certificate(pem)
    key = cert.public_key()
    if not isinstance(key, RSAPublicKey):
        raise PayPalSignatureError("certificate does not contain an RSA public key")
    return key


def verify_rsa_sha256(message: str, signature_b64: str, public_key: RSAPublicKey) -> None:
    try:
        signature = base64.b64decode(signature_b64, validate=True)
    except Exception as exc:
        raise PayPalSignatureError("invalid base64 transmission signature") from exc
    try:
        public_key.verify(
            signature,
            message.encode("utf-8"),
            padding.PKCS1v15(),
            hashes.SHA256(),
        )
    except InvalidSignature as exc:
        raise PayPalSignatureError("signature mismatch") from exc


def fetch_cert_pem(cert_url: str, *, timeout: float = 10.0) -> bytes:
    if not cert_url_allowed(cert_url):
        raise PayPalSignatureError(f"cert url host is not allowed: {cert_url!r}")
    with urlopen(cert_url, timeout=timeout) as response:
        return response.read()


def verify_paypal_signature(
    payload: bytes,
    headers: Dict[str, str],
    webhook_id: str,
    *,
    cert_pem: Optional[bytes] = None,
    allowed_hosts: Sequence[str] = DEFAULT_CERT_HOSTS,
) -> str:
    """Verify PayPal webhook headers against the raw body.

    Returns the signed message string on success.
    Pass cert_pem in tests to skip network fetch.
    """
    if not webhook_id:
        raise PayPalSignatureError("webhook id is not configured")

    def header(name: str) -> str:
        for key, value in headers.items():
            if key.lower() == name.lower():
                return value.strip()
        return ""

    transmission_id = header("paypal-transmission-id")
    transmission_time = header("paypal-transmission-time")
    transmission_sig = header("paypal-transmission-sig")
    cert_url = header("paypal-cert-url")
    auth_algo = header("paypal-auth-algo") or "SHA256withRSA"

    if not transmission_id or not transmission_time or not transmission_sig:
        raise PayPalSignatureError("missing PayPal transmission headers")
    if "SHA256" not in auth_algo.upper() and "SHA-256" not in auth_algo.upper():
        raise PayPalSignatureError(f"unsupported auth algo: {auth_algo}")

    message = signed_message(
        transmission_id=transmission_id,
        transmission_time=transmission_time,
        webhook_id=webhook_id,
        payload=payload,
    )

    if cert_pem is None:
        if not cert_url:
            raise PayPalSignatureError("missing paypal-cert-url")
        if not cert_url_allowed(cert_url, allowed_hosts=allowed_hosts):
            raise PayPalSignatureError(f"cert url host is not allowed: {cert_url!r}")
        cert_pem = fetch_cert_pem(cert_url)

    public_key = load_public_key_from_pem(cert_pem)
    verify_rsa_sha256(message, transmission_sig, public_key)
    return message


def parse_event(payload: bytes) -> Dict[str, Any]:
    data = json.loads(payload.decode())
    if not isinstance(data, dict):
        raise ValueError("paypal event must be an object")
    return data


def extract_opportunity_id(event: Dict[str, Any]) -> Optional[str]:
    """Best-effort opportunity id from a PayPal webhook resource."""
    resource = event.get("resource") or {}
    if not isinstance(resource, dict):
        return None

    def from_mapping(obj: Any) -> Optional[str]:
        if not isinstance(obj, dict):
            return None
        for key in ("opportunity_id", "custom_id", "customId", "custom"):
            val = obj.get(key)
            if isinstance(val, str) and val.strip():
                return val.strip()
        return None

    detail = resource.get("detail") if isinstance(resource.get("detail"), dict) else {}
    for candidate in (
        from_mapping(resource.get("metadata")),
        from_mapping(detail),
        from_mapping(detail.get("metadata") if isinstance(detail, dict) else None),
        from_mapping(resource.get("supplementary_data")),
        from_mapping(resource),
    ):
        if candidate:
            return candidate

    for unit in resource.get("purchase_units") or []:
        if not isinstance(unit, dict):
            continue
        if isinstance(unit.get("custom_id"), str) and unit["custom_id"].strip():
            return unit["custom_id"].strip()
        found = from_mapping(unit)
        if found:
            return found
    return None


def apply_paypal_event(swarm: Any, event: Dict[str, Any]) -> Dict[str, Any]:
    event_id = str(event.get("id") or "")
    if not event_id:
        raise ValueError("paypal event is missing id")
    if swarm.paypal_event_seen(event_id):
        return {"status": "duplicate", "event_id": event_id}

    event_type = str(event.get("event_type") or event.get("type") or "")
    if event_type not in PAID_EVENT_TYPES:
        swarm.remember_paypal_event(event_id)
        return {"status": "ignored", "event_id": event_id, "type": event_type}

    opportunity_id = extract_opportunity_id(event)
    opportunity = swarm.opportunities.get(opportunity_id) if opportunity_id else None
    if opportunity is None:
        swarm.remember_paypal_event(event_id)
        return {
            "status": "unmatched",
            "event_id": event_id,
            "opportunity_id": opportunity_id,
            "type": event_type,
        }

    if getattr(opportunity.stage, "value", opportunity.stage) == "closed_won":
        swarm.remember_paypal_event(event_id)
        return {
            "status": "already_closed",
            "event_id": event_id,
            "opportunity_id": opportunity_id,
        }

    result = swarm.close_won(opportunity, paid=True)
    swarm.remember_paypal_event(event_id)
    result["paypal_event_id"] = event_id
    result["paypal_type"] = event_type
    return result
