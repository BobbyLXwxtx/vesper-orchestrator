from vesper.decision import DecisionAuthority, DecisionLevel, Recommendation
from vesper.scoring import (
    apply_confidence_penalties,
    apply_risk_adjustments,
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
    assert "financial_transactions" in d.risk_breakdown.applied_adjustments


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
    assert d.assumptions
    assert "no_historical_similarity" in d.confidence_breakdown.applied_penalties


def test_context_flags_apply_confidence_penalties():
    total, applied = apply_confidence_penalties(
        "Ship the feature",
        {"missing_tests": True, "failed_validation": True},
        level=DecisionLevel.approved_standards,
    )
    assert total == 45.0  # 15 + 30
    assert "missing_tests" in applied
    assert "failed_validation" in applied
    assert "no_historical_similarity" not in applied


def test_phrase_and_flag_risk_adjustments_stack():
    total, applied = apply_risk_adjustments(
        "Deploy auth oauth change to production",
        {"pii_access": True},
    )
    assert "authentication_systems" in applied
    assert "production_systems" in applied
    assert "pii_access" in applied
    assert total >= 20 + 35 + 20


def test_missing_tests_phrase_lowers_confidence_vs_clean():
    a = DecisionAuthority()
    a.register_standard("feature", "Ship via standard feature path.")
    clean = a.resolve("Ship the feature")
    dirty = a.resolve("Ship the feature without tests and missing documentation")
    assert dirty.confidence < clean.confidence
    assert "missing_tests" in dirty.confidence_breakdown.applied_penalties
    assert "missing_documentation" in dirty.confidence_breakdown.applied_penalties
