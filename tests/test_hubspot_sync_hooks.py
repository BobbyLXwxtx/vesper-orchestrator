from unittest.mock import patch

from vesper.decision import DecisionAuthority
from vesper.growth import GrowthSwarm
from vesper.revenue import Account, RevenueSwarm
from vesper.revenue.models import DealStage


def test_handoff_includes_hubspot_key_without_token(monkeypatch):
    monkeypatch.delenv("HUBSPOT_ACCESS_TOKEN", raising=False)
    g = GrowthSwarm(DecisionAuthority())
    r = RevenueSwarm(DecisionAuthority())
    p = g.add_prospect("HS Co", email="a@b.com", decision_maker="Pat Lee")
    out = g.handoff_to_revenue(p, r)
    assert "hubspot" in out
    assert out["hubspot"].get("enabled") is False


def test_handoff_calls_sync_when_token(monkeypatch):
    monkeypatch.setenv("HUBSPOT_ACCESS_TOKEN", "pat-test")
    g = GrowthSwarm(DecisionAuthority())
    r = RevenueSwarm(DecisionAuthority())
    p = g.add_prospect("HS Co", email="a@b.com", decision_maker="Pat Lee")
    fake = {"enabled": True, "company_id": "c1", "contact_id": "ct1", "deal_id": "d1"}
    with patch("vesper.integrations.hubspot_sync.sync_handoff", return_value=fake):
        out = g.handoff_to_revenue(p, r)
    assert out["hubspot"]["deal_id"] == "d1"


def test_move_stage_syncs_when_deal_id(monkeypatch):
    monkeypatch.setenv("HUBSPOT_ACCESS_TOKEN", "pat-test")
    s = RevenueSwarm(DecisionAuthority())
    lead = s.create_lead(
        Account(name="Deal Co"),
        signals={"growth": 90, "funding": 80, "tech_fit": 90},
    )
    s.qualify(lead, budget=True, score=90)
    opp = s.create_opportunity(lead, amount_cents=4900)
    opp.hubspot_deal_id = "999"
    with patch(
        "vesper.integrations.hubspot_sync.sync_stage",
        return_value={"enabled": True, "deal_id": "999", "stage": "proposal"},
    ) as sync:
        out = s.move_stage(opp, DealStage.proposal, reason="demo")
    assert out.get("hubspot", {}).get("deal_id") == "999"
    sync.assert_called_once()
