from vesper.revenue.checkout_session import CheckoutError, create_checkout_session, session_form
import pytest


def test_form_binds_opportunity_to_the_session():
    body = session_form(
        price_id="price_123",
        opportunity_id="OPP-abc",
        success_url="https://example.com/ok?session_id={CHECKOUT_SESSION_ID}",
        cancel_url="https://example.com/cancel",
    )
    assert "mode=subscription" in body
    assert "line_items%5B0%5D%5Bprice%5D=price_123" in body
    assert "client_reference_id=OPP-abc" in body
    assert "metadata%5Bopportunity_id%5D=OPP-abc" in body


def test_create_uses_injected_poster():
    seen = {}

    def poster(secret, body):
        seen["secret"] = secret
        seen["body"] = body
        return {"id": "cs_test", "url": "https://checkout.stripe.com/c/pay/cs_test"}

    result = create_checkout_session(
        opportunity_id="OPP-abc",
        secret="sk_test",
        price_id="price_123",
        success_url="https://example.com/ok",
        cancel_url="https://example.com/cancel",
        poster=poster,
    )
    assert result["url"].startswith("https://checkout.stripe.com/")
    assert result["mode"] == "checkout_session"
    assert seen["secret"] == "sk_test"


def test_missing_key_does_not_call_stripe(monkeypatch):
    monkeypatch.delenv("STRIPE_SECRET_KEY", raising=False)
    monkeypatch.delenv("STRIPE_PRICE_ID", raising=False)
    with pytest.raises(CheckoutError):
        create_checkout_session(opportunity_id="OPP-abc", secret="", price_id="")
