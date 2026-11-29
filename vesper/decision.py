"""
Decision Authority Framework
Implements continuous autonomous decision-making so agents never pause for questions.

Hierarchy (highest priority first):
1. Approved Standards
2. Architecture Decisions (ADR)
3. Past Similar Decisions
4. Department Playbooks
5. Corporate Policies
6. Executive Objectives
7. Default Safe Behavior
"""

from __future__ import annotations
from datetime import datetime
from enum import Enum
from typing import Any, Dict, List, Optional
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


class Assumption(BaseModel):
    assumption_id: str = Field(default_factory=lambda: f"A-{uuid4().hex[:8]}")
    reason: str
    decision: str
    confidence: float
    source: str
    level: DecisionLevel = DecisionLevel.default_safe
    created_at: datetime = Field(default_factory=datetime.utcnow)
    validated: bool = False


class DecisionRecord(BaseModel):
    decision_id: str = Field(default_factory=lambda: str(uuid4()))
    objective: str
    chosen_path: str
    level_used: DecisionLevel
    expected_value: float = 0.0
    risk_score: float = 0.0
    policy_compliance: bool = True
    confidence: float = 0.0
    assumptions: List[str] = Field(default_factory=list)  # assumption_ids
    timestamp: datetime = Field(default_factory=datetime.utcnow)


class DecisionAuthority:
    """
    Replaces 'ask human' with policy / precedent / assumption resolution.
    Only escalates on legal, compliance, security, data-loss, financial, or architecture deadlock.
    """

    def __init__(self):
        self.assumptions: List[Assumption] = []
        self.decisions: List[DecisionRecord] = []
        # Simple in-memory knowledge (replace with vector store / KG later)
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

    def resolve(
        self,
        objective: str,
        context: Optional[Dict[str, Any]] = None,
    ) -> DecisionRecord:
        """
        Core method: given an objective with missing information,
        return a decision without asking a human.
        """
        context = context or {}
        level = DecisionLevel.default_safe
        chosen = "Proceed with conservative default that preserves system safety and recorded assumptions."
        confidence = 0.55
        assumption_ids: List[str] = []

        # Level 1 – Approved Standards
        for k, v in self.standards.items():
            if k.lower() in objective.lower() or any(k.lower() in str(c).lower() for c in context.values()):
                level = DecisionLevel.approved_standards
                chosen = v
                confidence = 0.92
                break

        # Level 2 – ADRs
        if level == DecisionLevel.default_safe:
            for k, v in self.adrs.items():
                if k.lower() in objective.lower():
                    level = DecisionLevel.architecture_decision
                    chosen = v
                    confidence = 0.88
                    break

        # Level 3 – Past similar (very lightweight for MVP)
        if level == DecisionLevel.default_safe and self.decisions:
            for d in reversed(self.decisions[-20:]):
                if any(word in d.objective.lower() for word in objective.lower().split()[:4]):
                    level = DecisionLevel.past_similar
                    chosen = d.chosen_path
                    confidence = min(0.85, d.confidence)
                    break

        # Level 4–6 would look up playbooks / policies / objectives similarly

        # Always record an assumption when we are not at top confidence
        if confidence < 0.9:
            a = Assumption(
                reason=f"Incomplete information for: {objective[:120]}",
                decision=chosen,
                confidence=confidence,
                source=level.value,
                level=level,
            )
            self.assumptions.append(a)
            assumption_ids.append(a.assumption_id)

        record = DecisionRecord(
            objective=objective,
            chosen_path=chosen,
            level_used=level,
            confidence=confidence,
            assumptions=assumption_ids,
            risk_score=max(0.0, 1.0 - confidence) * 40,
            policy_compliance=True,
        )
        self.decisions.append(record)
        return record

    def should_escalate(self, risk_score: float, tags: Optional[List[str]] = None) -> bool:
        """Only escalate on the explicit high-risk categories."""
        tags = tags or []
        high_risk = {"legal", "compliance", "security", "data_loss", "financial", "architecture_deadlock"}
        if any(t in high_risk for t in tags):
            return True
        return risk_score >= 80
