from vesper.decision import DecisionAuthority
from vesper.growth import Channel, ContentKind, GrowthSwarm
from vesper.revenue import RevenueSwarm


def test_week1_playbook_and_flywheel():
    g = GrowthSwarm(DecisionAuthority())
    out = g.week1_playbook("small law firms", "high intake costs")
    assert out["derivatives"] >= 3
    assert g.metrics().content_drafts >= 4


def test_outreach_draft_and_revenue_handoff():
    g = GrowthSwarm(DecisionAuthority())
    p = g.add_prospect(
        "ABC Law",
        decision_maker="Managing Partner",
        pain_hint="high intake costs",
        score=80,
        source="linkedin",
    )
    msg = g.draft_outreach(p, channel=Channel.email)
    assert msg.status.value == "draft"
    assert "intake" in msg.body.lower() or "admin" in msg.body.lower()

    rev = RevenueSwarm(authority=DecisionAuthority())
    handoff = g.handoff_to_revenue(p, rev)
    assert handoff["status"] == "handed_off"
    assert handoff["lead_id"] in rev.leads
    assert g.metrics().leads_handed_off == 1


def test_paid_spend_blocked_and_bad_channel():
    from vesper.growth.policies import spend_allowed

    assert spend_allowed(0) is True
    assert spend_allowed(1) is False
    g = GrowthSwarm()
    c = g.create_content(ContentKind.email_outreach, Channel.email, "hi", "body")
    assert c.status.value == "draft"
