import base64
from datetime import datetime, timedelta, timezone

import pytest
from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import padding, rsa
from cryptography.x509.oid import NameOID

from vesper.revenue.paypal_webhook import (
    PayPalSignatureError,
    cert_url_allowed,
    crc32_decimal,
    signed_message,
    verify_paypal_signature,
)


def _make_cert_and_key():
    key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    subject = issuer = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, "paypal-test")])
    now = datetime.now(timezone.utc)
    cert = (
        x509.CertificateBuilder()
        .subject_name(subject)
        .issuer_name(issuer)
        .public_key(key.public_key())
        .serial_number(x509.random_serial_number())
        .not_valid_before(now - timedelta(minutes=1))
        .not_valid_after(now + timedelta(days=1))
        .sign(key, hashes.SHA256())
    )
    pem = cert.public_bytes(serialization.Encoding.PEM)
    return key, pem


def test_crc32_is_unsigned_decimal():
    assert crc32_decimal(b"{}") == 2745614147
    assert crc32_decimal(b"") == 0


def test_signed_message_format():
    body = b'{"id":"WH-1"}'
    msg = signed_message(
        transmission_id="tx-1",
        transmission_time="2026-12-05T00:00:00Z",
        webhook_id="WH-ABC",
        payload=body,
    )
    assert msg == f"tx-1|2026-12-05T00:00:00Z|WH-ABC|{crc32_decimal(body)}"


def test_cert_url_allowlist():
    assert cert_url_allowed("https://api.paypal.com/v1/notifications/certs/CERT-1")
    assert cert_url_allowed("https://api.sandbox.paypal.com/cert.pem")
    assert not cert_url_allowed("https://evil.example/cert.pem")
    assert not cert_url_allowed("http://api.paypal.com/cert.pem")


def test_verify_valid_signature():
    key, pem = _make_cert_and_key()
    body = b'{"event_type":"INVOICING.INVOICE.PAID","id":"WH-TEST"}'
    transmission_id = "69d0947f-1234-5678-9abc-def012345678"
    transmission_time = "2026-12-05T06:00:00Z"
    webhook_id = "0EH40505U6650022J"
    message = signed_message(
        transmission_id=transmission_id,
        transmission_time=transmission_time,
        webhook_id=webhook_id,
        payload=body,
    )
    sig = base64.b64encode(
        key.sign(message.encode(), padding.PKCS1v15(), hashes.SHA256())
    ).decode()
    headers = {
        "paypal-transmission-id": transmission_id,
        "paypal-transmission-time": transmission_time,
        "paypal-transmission-sig": sig,
        "paypal-cert-url": "https://api.paypal.com/v1/notifications/certs/CERT-1",
        "paypal-auth-algo": "SHA256withRSA",
    }
    out = verify_paypal_signature(body, headers, webhook_id, cert_pem=pem)
    assert out == message


def test_tampered_body_fails():
    key, pem = _make_cert_and_key()
    body = b'{"ok":true}'
    transmission_id = "tx-2"
    transmission_time = "2026-12-05T06:00:00Z"
    webhook_id = "WH-2"
    message = signed_message(
        transmission_id=transmission_id,
        transmission_time=transmission_time,
        webhook_id=webhook_id,
        payload=body,
    )
    sig = base64.b64encode(
        key.sign(message.encode(), padding.PKCS1v15(), hashes.SHA256())
    ).decode()
    headers = {
        "PayPal-Transmission-Id": transmission_id,
        "PayPal-Transmission-Time": transmission_time,
        "PayPal-Transmission-Sig": sig,
        "PayPal-Cert-Url": "https://api.paypal.com/cert.pem",
        "PayPal-Auth-Algo": "SHA256withRSA",
    }
    with pytest.raises(PayPalSignatureError, match="signature mismatch"):
        verify_paypal_signature(b'{"ok":false}', headers, webhook_id, cert_pem=pem)


def test_disallowed_cert_host_without_injected_pem():
    headers = {
        "paypal-transmission-id": "tx",
        "paypal-transmission-time": "t",
        "paypal-transmission-sig": "YQ==",
        "paypal-cert-url": "https://evil.example/cert.pem",
        "paypal-auth-algo": "SHA256withRSA",
    }
    with pytest.raises(PayPalSignatureError, match="not allowed"):
        verify_paypal_signature(b"{}", headers, "WH-1")


def test_apply_paypal_paid_closes_opportunity():
    from vesper.decision import DecisionAuthority
    from vesper.revenue import Account, RevenueSwarm
    from vesper.revenue.paypal_webhook import apply_paypal_event

    swarm = RevenueSwarm(authority=DecisionAuthority())
    account = Account(name="Acme")
    lead = swarm.create_lead(account, signals={"growth": 90, "funding": 80, "tech_fit": 90})
    swarm.qualify(lead, budget=True, score=90)
    opp = swarm.create_opportunity(lead, amount_cents=4900)
    event = {
        "id": "WH-PAYPAL-1",
        "event_type": "INVOICING.INVOICE.PAID",
        "resource": {
            "id": "INV2-TEST",
            "metadata": {"opportunity_id": opp.opportunity_id},
            "status": "PAID",
        },
    }
    result = apply_paypal_event(swarm, event)
    assert result["status"] == "closed_won"
    assert swarm.opportunities[opp.opportunity_id].stage.value == "closed_won"
    again = apply_paypal_event(swarm, event)
    assert again["status"] == "duplicate"


def test_apply_unmatched_and_ignored():
    from vesper.decision import DecisionAuthority
    from vesper.revenue import RevenueSwarm
    from vesper.revenue.paypal_webhook import apply_paypal_event

    swarm = RevenueSwarm(authority=DecisionAuthority())
    ignored = apply_paypal_event(
        swarm,
        {"id": "WH-IGN", "event_type": "INVOICING.INVOICE.CREATED", "resource": {}},
    )
    assert ignored["status"] == "ignored"
    unmatched = apply_paypal_event(
        swarm,
        {
            "id": "WH-MISS",
            "event_type": "INVOICING.INVOICE.PAID",
            "resource": {"metadata": {"opportunity_id": "OPP-missing"}},
        },
    )
    assert unmatched["status"] == "unmatched"
