from vesper.revenue import (
    Account,
    AuthorityLevel,
    DealStage,
    QualificationFramework,
    RevenueSwarm,
    STAGE_THRESHOLDS,
    discount_approver,
    stage_may_auto,
)
from vesper.revenue.policies import APPROVED_PRODUCTS


def test_stage_thresholds_match_spec():
    assert STAGE_THRESHOLDS[DealStage.lead].min_confidence == 90
    assert STAGE_THRESHOLDS[DealStage.outreach].max_risk == 10
    assert STAGE_THRESHOLDS[DealStage.contract].min_confidence == 99


def test_discount_bands():
    assert discount_approver(5) == "auto"
    assert discount_approver(15) == "manager"
    assert discount_approver(25) == "director"
    assert discount_approver(40) == "executive"


def test_score_and_create_lead():
    swarm = RevenueSwarm()
    acc = Account(name="Acme Robotics", industry="manufacturing", company_size=200)
    lead = swarm.create_lead(
        acc,
        source="partner",
        signals={
            "growth": 80,
            "hiring": 70,
            "funding": 90,
            "tech_fit": 85,
            "size_fit": 75,
        },
    )
    assert lead.account_score > 0
    assert lead.lead_id in swarm.leads
    topics = [e.topic for e in swarm.bus.history]
    assert "lead.scored" in topics
    assert "lead.created" in topics


def test_unapproved_product_rejected():
    swarm = RevenueSwarm()
    acc = Account(name="Beta Co", industry="saas")
    lead = swarm.create_lead(acc, signals={"growth": 60, "tech_fit": 60, "size_fit": 60})
    try:
        swarm.create_opportunity(lead, amount_cents=4900, product="not_a_real_sku")
        assert False, "should reject unapproved product"
    except ValueError as e:
        assert "not in approved catalog" in str(e)


def test_approved_product_opportunity():
    swarm = RevenueSwarm()
    acc = Account(name="Gamma LLC", industry="fintech")
    lead = swarm.create_lead(
        acc,
        signals={
            "growth": 90,
            "funding": 80,
            "tech_fit": 90,
            "size_fit": 80,
            "hiring": 70,
        },
    )
    swarm.qualify(
        lead,
        framework=QualificationFramework.bant,
        budget=True,
        score=92,
        timeline_days=45,
    )
    product = next(iter(APPROVED_PRODUCTS))
    opp = swarm.create_opportunity(lead, amount_cents=4900, product=product)
    assert opp.opportunity_id in swarm.opportunities
    assert any(e.topic == "opportunity.created" for e in swarm.bus.history)


def test_proposal_requires_approved_template():
    swarm = RevenueSwarm()
    acc = Account(name="Delta Inc", industry="health")
    lead = swarm.create_lead(acc, signals={"growth": 70, "tech_fit": 70, "size_fit": 70})
    opp = swarm.create_opportunity(lead, amount_cents=9900, product="vesper_pro")
    try:
        swarm.generate_proposal(opp, template_id="custom_made_up")
        assert False
    except ValueError:
        pass
    out = swarm.generate_proposal(opp, template_id="std_proposal_v1")
    assert "template_id" in out


def test_contact_influence():
    swarm = RevenueSwarm()
    acc = Account(name="Epsilon", industry="logistics")
    swarm.score_account(acc, {"growth": 50, "tech_fit": 50, "size_fit": 50})
    from vesper.revenue.models import Contact

    c = Contact(account_id=acc.account_id, name="Pat CEO", title="CEO")
    c = swarm.score_contact(c, influence=96, authority=AuthorityLevel.economic_buyer)
    assert c.influence_score == 96
    assert c.authority_level == AuthorityLevel.economic_buyer


def test_metrics_shape():
    swarm = RevenueSwarm()
    m = swarm.metrics()
    assert set(m) >= {
        "accounts",
        "leads",
        "opportunities",
        "events",
        "pipeline_by_stage",
    }
