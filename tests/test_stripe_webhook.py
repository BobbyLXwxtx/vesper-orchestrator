import hashlib
import hmac
import json
import time

import pytest

from vesper.revenue import Account, RevenueSwarm
from vesper.revenue.stripe_webhook import (
    StripeSignatureError,
    apply_stripe_event,
    verify_stripe_signature,
)


SECRET = "whsec_test"


def _sign(payload: bytes, secret: str = SECRET, timestamp: int | None = None) -> str:
    timestamp = int(time.time()) if timestamp is None else timestamp
    digest = hmac.new(secret.encode(), f"{timestamp}.".encode() + payload, hashlib.sha256)
    return f"t={timestamp},v1={digest.hexdigest()}"


def _swarm_with_opp():
    swarm = RevenueSwarm()
    account = Account(name="Webhook Co", industry="saas")
    lead = swarm.create_lead(
        account, signals={"growth": 90, "tech_fit": 90, "funding": 80, "size_fit": 80}
    )
    opp = swarm.create_opportunity(lead, amount_cents=4900, product="vesper_pro")
    return swarm, opp


def test_rejects_bad_signature():
    payload = b"{}"
    with pytest.raises(StripeSignatureError):
        verify_stripe_signature(payload, "t=1,v1=deadbeef", SECRET, now=1)


def test_paid_session_closes_matching_opportunity():
    swarm, opp = _swarm_with_opp()
    event = {
        "id": "evt_1",
        "type": "checkout.session.completed",
        "data": {
            "object": {
                "payment_status": "paid",
                "client_reference_id": opp.opportunity_id,
                "amount_total": 4900,
            }
        },
    }
    result = apply_stripe_event(swarm, event)
    assert result["status"] == "closed_won"
    assert swarm.opportunities[opp.opportunity_id].stage.value == "closed_won"
    again = apply_stripe_event(swarm, event)
    assert again["status"] == "duplicate"


def test_unmatched_payment_does_not_close_anything():
    swarm, opp = _swarm_with_opp()
    event = {
        "id": "evt_2",
        "type": "checkout.session.completed",
        "data": {
            "object": {
                "payment_status": "paid",
                "client_reference_id": "OPP-missing",
            }
        },
    }
    result = apply_stripe_event(swarm, event)
    assert result["status"] == "unmatched"
    assert swarm.opportunities[opp.opportunity_id].stage.value != "closed_won"


def test_signature_round_trip():
    payload = json.dumps({"id": "evt_3"}).encode()
    now = int(time.time())
    header = _sign(payload, timestamp=now)
    verify_stripe_signature(payload, header, SECRET, now=now)
