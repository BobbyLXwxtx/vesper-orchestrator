"""Decision Authority — hierarchy + confidence/risk threshold engine."""
from __future__ import annotations
from typing import Any, Dict, List, Optional, Tuple

from .scoring import (
    Assumption,
    ConfidenceBreakdown,
    DecisionLevel,
    EnterpriseDecision,
    HIGH_RISK_TAGS,
    Recommendation,
    RiskBreakdown,
    apply_confidence_penalties,
    apply_risk_adjustments,
    confidence_level_label,
    risk_level_label,
)


class DecisionAuthority:
    """Policy/precedent resolution + confidence/risk threshold engine."""

    def __init__(self) -> None:
        self.assumptions: List[Assumption] = []
        self.decisions: List[EnterpriseDecision] = []
        self.standards: Dict[str, str] = {}
        self.adrs: Dict[str, str] = {}
        self.playbooks: Dict[str, str] = {}
        self.policies: Dict[str, str] = {}
        self.objectives: List[str] = []

    def register_standard(self, key: str, value: str) -> None:
        self.standards[key] = value

    def register_adr(self, key: str, value: str) -> None:
        self.adrs[key] = value

    def register_playbook(self, key: str, value: str) -> None:
        self.playbooks[key] = value

    def register_policy(self, key: str, value: str) -> None:
        self.policies[key] = value

    def set_objectives(self, objectives: List[str]) -> None:
        self.objectives = objectives

    def infer_escalation_tags(self, objective: str, context: Optional[Dict[str, Any]] = None) -> List[str]:
        from .scoring import ESCALATION_PHRASES

        context = context or {}
        found: List[str] = []
        explicit = context.get("tags") or []
        if isinstance(explicit, str):
            explicit = [explicit]
        for tag in explicit:
            if tag in HIGH_RISK_TAGS and tag not in found:
                found.append(tag)
        text = objective.lower()
        for tag, phrases in ESCALATION_PHRASES.items():
            if tag not in found and any(p in text for p in phrases):
                found.append(tag)
        return found

    def _match_catalog(self, catalog: Dict[str, str], text: str) -> Optional[Tuple[str, str]]:
        for key, value in catalog.items():
            if key.lower() in text.lower():
                return key, value
        return None

    def _resolve_path(self, objective: str, context: Dict[str, Any]) -> Tuple[DecisionLevel, str, float]:
        chosen = (
            "Proceed with conservative default that preserves system safety "
            "and recorded assumptions."
        )
        context_text = " ".join(str(v) for k, v in context.items() if k != "tags")
        matched = self._match_catalog(self.standards, objective) or (
            self._match_catalog(self.standards, context_text) if context_text else None
        )
        if matched:
            return DecisionLevel.approved_standards, matched[1], 0.92
        matched = self._match_catalog(self.adrs, objective)
        if matched:
            return DecisionLevel.architecture_decision, matched[1], 0.88
        if self.decisions:
            needles = [w for w in objective.lower().split() if len(w) > 3][:4]
            for prior in reversed(self.decisions[-20:]):
                if needles and all(word in prior.objective.lower() for word in needles):
                    return (
                        DecisionLevel.past_similar,
                        prior.chosen_path,
                        min(0.85, prior.confidence / 100.0),
                    )
        matched = self._match_catalog(self.playbooks, objective)
        if matched:
            return DecisionLevel.playbook, matched[1], 0.80
        matched = self._match_catalog(self.policies, objective)
        if matched:
            return DecisionLevel.corporate_policy, matched[1], 0.75
        if self.objectives:
            words = {w for w in objective.lower().split() if len(w) >= 5}
            for objective_text in self.objectives:
                target = {w for w in objective_text.lower().split() if len(w) >= 5}
                if words & target:
                    return (
                        DecisionLevel.executive_objective,
                        f"Proceed in line with executive objective: {objective_text}",
                        0.70,
                    )
        return DecisionLevel.default_safe, chosen, 0.55

    def _score_confidence(
        self,
        base_0_1: float,
        level: DecisionLevel,
        objective: str,
        context: Dict[str, Any],
    ) -> ConfidenceBreakdown:
        source = {
            DecisionLevel.approved_standards: 96.0,
            DecisionLevel.architecture_decision: 92.0,
            DecisionLevel.past_similar: 88.0,
            DecisionLevel.playbook: 84.0,
            DecisionLevel.corporate_policy: 82.0,
            DecisionLevel.executive_objective: 78.0,
            DecisionLevel.default_safe: 72.0,
        }[level]
        evidence = min(100.0, base_0_1 * 100.0 + (8.0 if context else 0.0))
        if level in (
            DecisionLevel.approved_standards,
            DecisionLevel.architecture_decision,
            DecisionLevel.past_similar,
        ):
            historical = 90.0
        elif self.decisions:
            historical = 55.0
        else:
            historical = 45.0
        validation = float(context.get("validation_success", 80.0))
        if context.get("failed_validation"):
            validation = min(validation, 20.0)
        agreement = float(context.get("agent_agreement", 80.0))

        penalties, applied = apply_confidence_penalties(objective, context, level=level)
        total = (
            source * 0.30
            + evidence * 0.25
            + historical * 0.20
            + validation * 0.15
            + agreement * 0.10
            - penalties
        )
        total = max(0.0, min(100.0, total))
        return ConfidenceBreakdown(
            source_reliability=source,
            evidence_completeness=evidence,
            historical_similarity=historical,
            validation_success=validation,
            agent_agreement=agreement,
            penalties=penalties,
            applied_penalties=applied,
            total=round(total, 2),
        )

    def _score_risk(
        self,
        objective: str,
        tags: List[str],
        context: Dict[str, Any],
    ) -> RiskBreakdown:
        text = objective.lower()
        security, financial, operational = 10.0, 8.0, 12.0
        customer, compliance, reputational = 10.0, 8.0, 8.0

        if "security" in tags or any(p in text for p in ("auth", "credential", "exploit")):
            security = 80.0
        if "financial" in tags or any(
            p in text for p in ("payment", "wire transfer", "payroll", "move funds")
        ):
            financial = 90.0
        if "compliance" in tags or "legal" in tags:
            compliance = 70.0
        if "data_loss" in tags:
            operational, security = 85.0, max(security, 70.0)
        if any(p in text for p in ("customer", "user-facing", "public")):
            customer, reputational = 45.0, 40.0
        if any(p in text for p in ("docs", "unit test", "logging", "dashboard", "readme")):
            security = min(security, 8.0)
            financial = min(financial, 5.0)
            operational = min(operational, 10.0)
            customer = min(customer, 8.0)

        base = (
            security * 0.25
            + financial * 0.20
            + operational * 0.20
            + customer * 0.15
            + compliance * 0.10
            + reputational * 0.10
        )
        adjustments, applied = apply_risk_adjustments(objective, context, tags)
        total = max(0.0, min(100.0, base + adjustments))
        return RiskBreakdown(
            security=security,
            financial=financial,
            operational=operational,
            customer_impact=customer,
            compliance=compliance,
            reputational=reputational,
            adjustments=adjustments,
            applied_adjustments=applied,
            total=round(total, 2),
        )

    def _score_impact_cost(self, objective: str, risk: float) -> Tuple[float, float]:
        text = objective.lower()
        impact = 30.0 + min(50.0, risk * 0.4)
        if any(p in text for p in ("architecture", "migration", "production", "identity")):
            impact = max(impact, 70.0)
        if any(p in text for p in ("docs", "unit test", "logging", "dashboard")):
            impact = min(impact, 20.0)
        cost = 40.0 if any(p in text for p in ("rewrite", "migration", "infra")) else 10.0
        return round(min(100.0, impact), 2), round(min(100.0, cost), 2)

    def _recommend(
        self,
        confidence: float,
        risk: float,
        policy: float,
        tags: List[str],
    ) -> Tuple[Recommendation, bool, bool]:
        if tags and any(t in HIGH_RISK_TAGS for t in tags):
            if risk >= 50 or confidence < 95:
                return Recommendation.escalate, True, True
        if confidence < 50:
            return Recommendation.reject, True, True
        if confidence < 70 or risk > 70:
            return Recommendation.escalate, True, True
        if confidence >= 95 and risk <= 20 and policy >= 100:
            return Recommendation.execute, False, risk > 15
        if confidence >= 90 and risk <= 35 and policy >= 100:
            return Recommendation.validate, True, True
        if 80 <= confidence < 90 and risk <= 50:
            return Recommendation.consensus, True, True
        if 70 <= confidence < 80 or 51 <= risk <= 70:
            return Recommendation.executive_review, True, True
        if confidence >= 80 and risk <= 50:
            return Recommendation.validate, True, True
        return Recommendation.escalate, True, True

    def resolve(
        self,
        objective: str,
        context: Optional[Dict[str, Any]] = None,
    ) -> EnterpriseDecision:
        context = dict(context or {})
        tags = self.infer_escalation_tags(objective, context)
        level, chosen, base_conf = self._resolve_path(objective, context)
        conf_bd = self._score_confidence(base_conf, level, objective, context)
        risk_bd = self._score_risk(objective, tags, context)
        impact, cost = self._score_impact_cost(objective, risk_bd.total)
        policy = 0.0 if tags else 100.0
        recommendation, validation_required, audit_required = self._recommend(
            conf_bd.total, risk_bd.total, policy, tags
        )
        assumption_ids: List[str] = []
        if conf_bd.total < 90 or level == DecisionLevel.default_safe:
            a = Assumption(
                reason=f"Incomplete information for: {objective[:120]}",
                decision=chosen,
                confidence=conf_bd.total / 100.0,
                source=level.value,
                level=level,
            )
            self.assumptions.append(a)
            assumption_ids.append(a.assumption_id)
        record = EnterpriseDecision(
            objective=objective,
            chosen_path=chosen,
            level_used=level,
            confidence=conf_bd.total,
            confidence_level=confidence_level_label(conf_bd.total),
            risk=risk_bd.total,
            risk_level=risk_level_label(risk_bd.total),
            impact=impact,
            cost=cost,
            policy_compliance=policy,
            recommendation=recommendation,
            validation_required=validation_required,
            audit_required=audit_required,
            assumptions=assumption_ids,
            tags=tags,
            confidence_breakdown=conf_bd,
            risk_breakdown=risk_bd,
        )
        self.decisions.append(record)
        return record

    def should_escalate(self, risk_score: float, tags: Optional[List[str]] = None) -> bool:
        tags = tags or []
        if any(t in HIGH_RISK_TAGS for t in tags):
            return True
        return risk_score >= 70

    def may_auto_execute(self, decision: EnterpriseDecision) -> bool:
        return decision.recommendation in (
            Recommendation.execute,
            Recommendation.validate,
        )
