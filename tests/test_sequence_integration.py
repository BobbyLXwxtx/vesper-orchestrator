from vesper.decision import DecisionAuthority
from vesper.growth import GrowthSwarm
from vesper.revenue import RevenueSwarm


def test_handoff_enrolls_sequence_when_email_present():
    g = GrowthSwarm(DecisionAuthority())
    r = RevenueSwarm(DecisionAuthority())
    p = g.add_prospect(
        "Integrate Co",
        email="ops@integrate.co",
        pain_hint="manual follow-up",
        score=75,
    )
    out = g.handoff_to_revenue(p, r, auto_sequence=True, offer="Vesper Pro")
    assert out["status"] == "handed_off"
    assert out["lead_id"] in r.leads
    assert "sequence_id" in out
    assert out["sequence_id"] in g.sequences
    summary = g.sequences_summary()
    assert summary["total"] >= 1
    assert summary["due_steps"] >= 1


def test_handoff_skips_sequence_without_email():
    g = GrowthSwarm(DecisionAuthority())
    r = RevenueSwarm(DecisionAuthority())
    p = g.add_prospect("No Mail Inc", score=60)
    out = g.handoff_to_revenue(p, r, auto_sequence=True)
    assert out["status"] == "handed_off"
    assert "sequence_id" not in out
