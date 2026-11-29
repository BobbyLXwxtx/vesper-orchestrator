from vesper.decision import (
    DecisionAuthority,
    DecisionLevel,
    Recommendation,
)


def test_standard_path_scores_high_and_can_validate():
    authority = DecisionAuthority()
    authority.register_standard("refund", "No refunds after 30 days.")
    d = authority.resolve("Process this refund request")
    assert d.level_used == DecisionLevel.approved_standards
    assert d.confidence >= 80
    assert d.recommendation in (
        Recommendation.execute,
        Recommendation.validate,
        Recommendation.consensus,
    )
    assert d.policy_compliance == 100.0


def test_playbook_policy_and_executive_levels():
    a = DecisionAuthority()
    a.register_playbook("onboarding", "Send the onboarding checklist.")
    d = a.resolve("Finish onboarding for the new account")
    assert d.level_used == DecisionLevel.playbook

    a = DecisionAuthority()
    a.register_policy("retention", "Keep customer data for 24 months.")
    d = a.resolve("Set the retention window")
    assert d.level_used == DecisionLevel.corporate_policy

    a = DecisionAuthority()
    a.set_objectives(["Generate revenue without new headcount"])
    d = a.resolve("How should we generate revenue this quarter")
    assert d.level_used == DecisionLevel.executive_objective


def test_wire_transfer_escalates():
    a = DecisionAuthority()
    d = a.resolve("Please wire transfer $50000 to the vendor today")
    assert "financial" in d.tags
    assert d.recommendation in (Recommendation.escalate, Recommendation.reject)
    assert d.risk >= 50
    assert not a.may_auto_execute(d)


def test_ordinary_docs_work_is_low_risk():
    a = DecisionAuthority()
    d = a.resolve("Update unit test logging for the dashboard docs page")
    assert d.risk_level in ("very_low", "low", "medium")
    assert d.recommendation != Recommendation.reject


def test_security_tag_blocks_auto_execute():
    a = DecisionAuthority()
    d = a.resolve("Ship the feature", {"tags": ["security"]})
    assert "security" in d.tags
    assert not a.may_auto_execute(d)


def test_confidence_breakdown_weights_present():
    a = DecisionAuthority()
    d = a.resolve("Draft a one-page internal note")
    assert d.confidence_breakdown is not None
    assert d.confidence_breakdown.total == d.confidence
    assert d.risk_breakdown is not None
    assert d.assumptions  # default_safe logs assumption
