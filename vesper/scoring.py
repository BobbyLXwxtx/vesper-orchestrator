"""Scoring models and labels for the Decision Authority threshold engine."""

from __future__ import annotations

from datetime import datetime
from enum import Enum
from typing import List, Optional, Tuple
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

RISK_KEYWORDS: List[Tuple[tuple, float]] = [
    (("production", "prod deploy", "prod release"), 20),
    (("customer data", "user data"), 15),
    (("pii", "personal data", "ssn"), 20),
    (("payment", "stripe", "invoice charge", "payroll"), 30),
    (("auth", "authentication", "oauth", "identity"), 35),
    (("security control", "firewall", "iam policy"), 30),
    (("external api", "third-party", "webhook"), 10),
]

CONFIDENCE_PENALTIES: List[Tuple[tuple, float]] = [
    (("missing requirement", "tbd", "unknown"), 10),
    (("no test", "without tests", "untested"), 15),
    (("no docs", "undocumented"), 5),
    (("new domain", "first time"), 10),
    (("complex", "high complexity", "rewrite"), 15),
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
    total: float


class RiskBreakdown(BaseModel):
    security: float
    financial: float
    operational: float
    customer_impact: float
    compliance: float
    reputational: float
    adjustments: float = 0.0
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
