"""Revenue swarm domain models — leads through renewal."""

from __future__ import annotations

from datetime import datetime
from enum import Enum
from typing import Any, Dict, List, Optional
from uuid import uuid4

from pydantic import BaseModel, Field


class AuthorityLevel(str, Enum):
    economic_buyer = "economic_buyer"
    champion = "champion"
    influencer = "influencer"
    blocker = "blocker"
    user = "user"
    unknown = "unknown"


class DealStage(str, Enum):
    lead = "lead"
    outreach = "outreach"
    qualified = "qualified"
    opportunity = "opportunity"
    proposal = "proposal"
    negotiation = "negotiation"
    contract = "contract"
    closed_won = "closed_won"
    closed_lost = "closed_lost"
    onboarded = "onboarded"
    renewal = "renewal"
    expansion = "expansion"


class QualificationFramework(str, Enum):
    meddicc = "meddicc"
    bant = "bant"
    spiced = "spiced"


class Account(BaseModel):
    account_id: str = Field(default_factory=lambda: f"ACC-{uuid4().hex[:8]}")
    name: str
    industry: str = ""
    company_size: Optional[int] = None
    revenue_band: str = ""
    tech_stack: List[str] = Field(default_factory=list)
    location: str = ""
    account_score: float = 0.0
    buying_probability: float = 0.0
    metadata: Dict[str, Any] = Field(default_factory=dict)


class Contact(BaseModel):
    contact_id: str = Field(default_factory=lambda: f"CON-{uuid4().hex[:8]}")
    account_id: str
    name: str
    title: str = ""
    email: Optional[str] = None
    influence_score: float = 0.0
    authority_level: AuthorityLevel = AuthorityLevel.unknown


class Lead(BaseModel):
    lead_id: str = Field(default_factory=lambda: f"LED-{uuid4().hex[:8]}")
    account_id: str
    source: str = "manual"
    status: str = "new"
    account_score: float = 0.0
    buying_probability: float = 0.0
    recommended_action: str = "review"
    confidence: float = 0.0
    risk: float = 0.0
    created_at: datetime = Field(default_factory=datetime.utcnow)


class QualificationResult(BaseModel):
    framework: QualificationFramework
    qualification_score: float
    budget: bool = False
    timeline_days: Optional[int] = None
    status: str = "mql"
    notes: str = ""


class Opportunity(BaseModel):
    opportunity_id: str = Field(default_factory=lambda: f"OPP-{uuid4().hex[:8]}")
    account_id: str
    lead_id: Optional[str] = None
    stage: DealStage = DealStage.opportunity
    amount_cents: int = 0
    currency: str = "usd"
    win_probability: float = 0.0
    risk: float = 0.0
    discount_pct: float = 0.0
    product: str = "vesper_pro"
    buying_committee: List[str] = Field(default_factory=list)
    close_plan: str = ""
    created_at: datetime = Field(default_factory=datetime.utcnow)
    updated_at: datetime = Field(default_factory=datetime.utcnow)
    owner: str = "founder"
    next_step: str = ""
    lost_reason: str = ""


class DealRisk(BaseModel):
    sponsor_risk: float = 0.0
    competition_risk: float = 0.0
    budget_risk: float = 0.0
    timing_risk: float = 0.0
    procurement_risk: float = 0.0
    total: float = 0.0
    win_probability: float = 0.0


class PipelineTransition(BaseModel):
    transition_id: str = Field(default_factory=lambda: f"TR-{uuid4().hex[:8]}")
    opportunity_id: str
    from_stage: DealStage
    to_stage: DealStage
    reason: str = ""
    actor: str = "system"
    amount_cents: int = 0
    created_at: datetime = Field(default_factory=datetime.utcnow)


class PipelineStageBucket(BaseModel):
    stage: DealStage
    count: int = 0
    amount_cents: int = 0
    opportunity_ids: List[str] = Field(default_factory=list)


class PipelineSnapshot(BaseModel):
    generated_at: datetime = Field(default_factory=datetime.utcnow)
    stages: List[PipelineStageBucket] = Field(default_factory=list)
    total_open_cents: int = 0
    total_open_deals: int = 0
    weighted_pipeline_cents: int = 0
    closed_won_cents: int = 0
    closed_lost_count: int = 0
    transitions_recorded: int = 0


class RevenueEvent(BaseModel):
    event_id: str = Field(default_factory=lambda: str(uuid4()))
    topic: str
    payload: Dict[str, Any] = Field(default_factory=dict)
    timestamp: datetime = Field(default_factory=datetime.utcnow)


class StageGateDecision(BaseModel):
    stage: DealStage
    confidence: float
    risk: float
    auto: bool
    reason: str
    recommendation: str
