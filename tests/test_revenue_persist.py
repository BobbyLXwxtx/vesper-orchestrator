import os
import tempfile

from vesper.revenue import Account, RevenueSwarm


def test_sqlite_persists_lead_and_reload():
    with tempfile.TemporaryDirectory() as td:
        path = os.path.join(td, "rev.db")
        s1 = RevenueSwarm(db_path=path)
        acc = Account(name="Persist Co", industry="saas")
        lead = s1.create_lead(
            acc,
            signals={
                "growth": 80,
                "tech_fit": 80,
                "size_fit": 70,
                "funding": 60,
            },
        )
        lead_id = lead.lead_id
        assert s1.metrics()["persistent"] is True

        s2 = RevenueSwarm(db_path=path)
        assert lead_id in s2.leads
        assert s2.leads[lead_id].account_score == lead.account_score
        assert len(s2.bus.history) >= 1


def test_close_won_returns_live_checkout():
    swarm = RevenueSwarm()
    acc = Account(name="Checkout Co", industry="fintech")
    lead = swarm.create_lead(
        acc,
        signals={
            "growth": 90,
            "tech_fit": 90,
            "funding": 80,
            "size_fit": 80,
        },
    )
    opp = swarm.create_opportunity(lead, amount_cents=4900, product="vesper_pro")
    result = swarm.close_won(opp)
    assert result["checkout_url"] == "https://buy.stripe.com/bJe5kEcfQ9qJdB0dmv3Je00"
    assert result["opportunity"]["stage"] == "closed_won"
