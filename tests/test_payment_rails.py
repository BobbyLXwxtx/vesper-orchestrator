import os
from vesper.revenue.payment_rails import active_checkout_urls, payment_options


def test_stripe_always_active():
    rails = payment_options("OPP-1")
    stripe = next(r for r in rails if r["provider"] == "stripe")
    assert stripe["active"] is True
    assert "client_reference_id=OPP-1" in stripe["url"]


def test_paypal_and_coinbase_opt_in(monkeypatch):
    monkeypatch.setenv("PAYPAL_PAYMENT_LINK", "https://www.paypal.com/ncp/payment/test")
    monkeypatch.setenv("COINBASE_PAYMENT_LINK", "https://commerce.coinbase.com/checkout/test")
    active = active_checkout_urls("OPP-9")
    assert "stripe" in active
    assert active["paypal"].startswith("https://www.paypal.com/")
    assert active["coinbase"].startswith("https://commerce.coinbase.com/")


def test_inactive_without_env(monkeypatch):
    monkeypatch.delenv("PAYPAL_PAYMENT_LINK", raising=False)
    monkeypatch.delenv("COINBASE_PAYMENT_LINK", raising=False)
    rails = {r["provider"]: r for r in payment_options()}
    assert rails["paypal"]["active"] is False
    assert rails["coinbase"]["active"] is False
