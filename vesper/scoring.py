"""Scoring models, labels, and dynamic penalty/adjustment rules."""

from __future__ import annotations

from datetime import datetime
from enum import Enum
from typing import Any, Dict, List, Optional, Sequence, Tuple
from uuid import uuid4

from pydantic import BaseModel, Field


class DecisionLevel(str, Enum):
    approved_standards = "approved_standards"
    architecture_decision = "architecture_decision"
    past_similar = "past_similar"
    playbook = "playbook"
    corporate_policy = "corporate_policy"
    executive_objective = "executive_objective"
    default_safe = "default_safe"


class Recommendation(str, Enum):
    execute = "execute"
    validate = "validate"
    consensus = "consensus"
    executive_review = "executive_review"
    escalate = "escalate"
    reject = "reject"


HIGH_RISK_TAGS = {
    "legal",
    "compliance",
    "security",
    "data_loss",
    "financial",
    "architecture_deadlock",
}

ESCALATION_PHRASES = {
    "legal": ("lawsuit", "subpoena", "legal hold", "attorney-client"),
    "compliance": ("gdpr breach", "hipaa", "regulatory violation", "soc 2 failure"),
    "security": (
        "credential leak",
        "private key exposed",
        "unauthorized access",
        "exploit in production",
    ),
    "data_loss": (
        "drop database",
        "wipe production",
        "delete production data",
        "irreversible delete",
    ),
    "financial": (
        "wire transfer",
        "move funds",
        "charge the customer",
        "issue a refund",
    ),
    "architecture_deadlock": ("architecture deadlock", "conflicting adr"),
}


CONFIDENCE_PENALTY_RULES: List[Dict[str, Any]] = [
    {
        "id": "missing_requirements",
        "amount": 10.0,
        "phrases": ("missing requirement", "tbd", "unknown requirement", "requirements unclear"),
        "context_flags": ("missing_requirements",),
    },
    {
        "id": "missing_tests",
        "amount": 15.0,
        "phrases": ("no test", "without tests", "untested", "missing tests"),
        "context_flags": ("missing_tests",),
    },
    {
        "id": "missing_documentation",
        "amount": 5.0,
        "phrases": ("no docs", "undocumented", "missing documentation"),
        "context_flags": ("missing_documentation",),
    },
    {
        "id": "new_domain_logic",
        "amount": 10.0,
        "phrases": ("new domain", "first time", "novel logic", "unfamiliar domain"),
        "context_flags": ("new_domain_logic",),
    },
    {
        "id": "high_complexity",
        "amount": 15.0,
        "phrases": ("complex", "high complexity", "rewrite", "multi-system"),
        "context_flags": ("high_complexity",),
    },
    {
        "id": "failed_validation",
        "amount": 30.0,
        "phrases": ("failed validation", "validation failed", "tests failed"),
        "context_flags": ("failed_validation",),
    },
]

RISK_ADJUSTMENT_RULES: List[Dict[str, Any]] = [
    {
        "id": "production_systems",
        "amount": 20.0,
        "phrases": ("production", "prod deploy", "prod release", "prod environment"),
        "context_flags": ("production_systems",),
    },
    {
        "id": "customer_data",
        "amount": 15.0,
        "phrases": ("customer data", "user data", "customer records"),
        "context_flags": ("customer_data",),
    },
    {
        "id": "pii_access",
        "amount": 20.0,
        "phrases": ("pii", "personal data", "ssn", "personally identifiable"),
        "context_flags": ("pii_access",),
    },
    {
        "id": "financial_transactions",
        "amount": 25.0,
        "phrases": ("financial transaction", "wire transfer", "move funds", "ledger transfer"),
        "context_flags": ("financial_transactions",),
    },
    {
        "id": "security_controls",
        "amount": 30.0,
        "phrases": ("security control", "firewall", "iam policy", "security policy"),
        "context_flags": ("security_controls",),
    },
    {
        "id": "external_integrations",
        "amount": 10.0,
        "phrases": ("external api", "third-party", "webhook", "external integration"),
        "context_flags": ("external_integrations",),
    },
    {
        "id": "payment_systems",
        "amount": 30.0,
        "phrases": ("payment", "stripe", "invoice charge", "payroll", "payment system"),
        "context_flags": ("payment_systems",),
    },
    {
        "id": "authentication_systems",
        "amount": 35.0,
        "phrases": ("auth", "authentication", "oauth", "identity", "sso"),
        "context_flags": ("authentication_systems",),
    },
]

RISK_KEYWORDS: List[Tuple[tuple, float]] = [
    (tuple(r["phrases"]), r["amount"]) for r in RISK_ADJUSTMENT_RULES
]
CONFIDENCE_PENALTIES: List[Tuple[tuple, float]] = [
    (tuple(r["phrases"]), r["amount"]) for r in CONFIDENCE_PENALTY_RULES
]


class Assumption(BaseModel):
    assumption_id: str = Field(default_factory=lambda: f"A-{uuid4().hex[:8]}")
    reason: str
    decision: str
    confidence: float
    source: str
    level: DecisionLevel = DecisionLevel.default_safe
    created_at: datetime = Field(default_factory=datetime.utcnow)
    validated: bool = False


class ConfidenceBreakdown(BaseModel):
    source_reliability: float
    evidence_completeness: float
    historical_similarity: float
    validation_success: float
    agent_agreement: float
    penalties: float = 0.0
    applied_penalties: List[str] = Field(default_factory=list)
    total: float


class RiskBreakdown(BaseModel):
    security: float
    financial: float
    operational: float
    customer_impact: float
    compliance: float
    reputational: float
    adjustments: float = 0.0
    applied_adjustments: List[str] = Field(default_factory=list)
    total: float


class EnterpriseDecision(BaseModel):
    decision_id: str = Field(default_factory=lambda: str(uuid4()))
    agent: str = "decision_authority"
    objective: str
    chosen_path: str
    level_used: DecisionLevel
    confidence: float
    confidence_level: str
    risk: float
    risk_level: str
    impact: float
    cost: float
    policy_compliance: float
    recommendation: Recommendation
    validation_required: bool
    audit_required: bool
    assumptions: List[str] = Field(default_factory=list)
    tags: List[str] = Field(default_factory=list)
    confidence_breakdown: Optional[ConfidenceBreakdown] = None
    risk_breakdown: Optional[RiskBreakdown] = None
    timestamp: datetime = Field(default_factory=datetime.utcnow)

    @property
    def risk_score(self) -> float:
        return self.risk

    @property
    def policy_compliance_bool(self) -> bool:
        return self.policy_compliance >= 100.0


DecisionRecord = EnterpriseDecision


def confidence_level_label(score: float) -> str:
    if score >= 95:
        return "very_high"
    if score >= 90:
        return "high"
    if score >= 80:
        return "acceptable"
    if score >= 70:
        return "moderate"
    if score >= 60:
        return "low"
    return "insufficient"


def risk_level_label(score: float) -> str:
    if score <= 15:
        return "very_low"
    if score <= 30:
        return "low"
    if score <= 50:
        return "medium"
    if score <= 75:
        return "high"
    return "critical"


def _truthy_flag(context: Dict[str, Any], key: str) -> bool:
    val = context.get(key)
    if val is True:
        return True
    if isinstance(val, (int, float)) and val != 0:
        return True
    if isinstance(val, str) and val.lower() in {"1", "true", "yes"}:
        return True
    return False


def apply_confidence_penalties(
    objective: str,
    context: Optional[Dict[str, Any]] = None,
    *,
    level: Optional[DecisionLevel] = None,
) -> Tuple[float, List[str]]:
    """Return (total_penalty, applied_rule_ids) for dynamic confidence adjustments."""
    context = context or {}
    text = objective.lower()
    total = 0.0
    applied: List[str] = []

    for rule in CONFIDENCE_PENALTY_RULES:
        hit = any(p in text for p in rule["phrases"])
        hit = hit or any(_truthy_flag(context, f) for f in rule["context_flags"])
        if hit:
            total += float(rule["amount"])
            applied.append(rule["id"])

    quiet = any(
        q in text
        for q in ("docs", "documentation", "unit test", "logging", "dashboard", "readme", "typo")
    )
    if (
        level == DecisionLevel.default_safe
        and not quiet
        and "no_historical_similarity" not in applied
    ):
        total += 20.0
        applied.append("no_historical_similarity")

    if "confidence_penalty" in context:
        extra = float(context["confidence_penalty"])
        if extra > 0:
            total += extra
            applied.append("context_confidence_penalty")

    return round(total, 2), applied


def apply_risk_adjustments(
    objective: str,
    context: Optional[Dict[str, Any]] = None,
    tags: Optional[Sequence[str]] = None,
) -> Tuple[float, List[str]]:
    """Return (total_adjustment, applied_rule_ids) for dynamic risk increases."""
    context = context or {}
    tags = list(tags or [])
    text = objective.lower()
    total = 0.0
    applied: List[str] = []

    for rule in RISK_ADJUSTMENT_RULES:
        hit = any(p in text for p in rule["phrases"])
        hit = hit or any(_truthy_flag(context, f) for f in rule["context_flags"])
        if hit:
            total += float(rule["amount"])
            applied.append(rule["id"])

    tag_map = {
        "financial": ("financial_transactions", 25.0),
        "security": ("security_controls", 30.0),
        "data_loss": ("production_systems", 20.0),
    }
    for tag, (rule_id, amount) in tag_map.items():
        if tag in tags and rule_id not in applied:
            total += amount
            applied.append(rule_id)

    if "risk_adjustment" in context:
        extra = float(context["risk_adjustment"])
        if extra != 0:
            total += extra
            applied.append("context_risk_adjustment")

    return round(total, 2), applied
