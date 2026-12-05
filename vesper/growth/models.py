"""$0 Growth stack models — content, distribution, outreach (no paid ads)."""

from __future__ import annotations

from datetime import datetime
from enum import Enum
from typing import Dict, List, Optional
from uuid import uuid4

from pydantic import BaseModel, Field


class Channel(str, Enum):
    linkedin = "linkedin"
    x = "x"
    reddit = "reddit"
    medium = "medium"
    quora = "quora"
    email = "email"
    blog = "blog"
    community = "community"


class ContentKind(str, Enum):
    linkedin_post = "linkedin_post"
    x_thread = "x_thread"
    reddit_post = "reddit_post"
    blog_article = "blog_article"
    lead_magnet = "lead_magnet"
    case_study = "case_study"
    video_script = "video_script"
    email_outreach = "email_outreach"


class ContentStatus(str, Enum):
    draft = "draft"
    approved = "approved"
    published = "published"
    rejected = "rejected"


class NicheInsight(BaseModel):
    insight_id: str = Field(default_factory=lambda: str(uuid4()))
    niche: str
    pain: str
    urgency: str = "medium"
    buyers: str = ""
    competitors: List[str] = Field(default_factory=list)
    confidence: float = 0.0
    sources: List[str] = Field(default_factory=list)
    created_at: datetime = Field(default_factory=datetime.utcnow)


class ContentPiece(BaseModel):
    content_id: str = Field(default_factory=lambda: str(uuid4()))
    kind: ContentKind
    channel: Channel
    title: str
    body: str
    status: ContentStatus = ContentStatus.draft
    niche: str = ""
    parent_id: Optional[str] = None
    metadata: Dict[str, str] = Field(default_factory=dict)
    created_at: datetime = Field(default_factory=datetime.utcnow)


class Prospect(BaseModel):
    prospect_id: str = Field(default_factory=lambda: str(uuid4()))
    company: str
    decision_maker: str = ""
    role: str = ""
    email: str = ""
    linkedin_url: str = ""
    source: str = "manual"
    pain_hint: str = ""
    score: float = 0.0
    status: str = "new"
    created_at: datetime = Field(default_factory=datetime.utcnow)


class OutreachMessage(BaseModel):
    message_id: str = Field(default_factory=lambda: str(uuid4()))
    prospect_id: str
    channel: Channel
    subject: str = ""
    body: str
    status: ContentStatus = ContentStatus.draft
    formula: str = "pain_solution_proof_call"
    created_at: datetime = Field(default_factory=datetime.utcnow)


class GrowthMetrics(BaseModel):
    insights: int = 0
    content_drafts: int = 0
    content_published: int = 0
    prospects: int = 0
    outreach_drafts: int = 0
    leads_handed_off: int = 0


class SequenceStatus(str, Enum):
    draft = "draft"
    active = "active"
    paused = "paused"
    completed = "completed"
    cancelled = "cancelled"


class SequenceStepStatus(str, Enum):
    pending = "pending"
    due = "due"
    sent = "sent"
    skipped = "skipped"
    failed = "failed"


class SequenceStep(BaseModel):
    step_id: str = Field(default_factory=lambda: str(uuid4()))
    order: int = 0
    delay_days: int = 0
    subject: str
    body: str
    status: SequenceStepStatus = SequenceStepStatus.pending
    due_at: Optional[datetime] = None
    sent_at: Optional[datetime] = None


class EmailSequence(BaseModel):
    sequence_id: str = Field(default_factory=lambda: str(uuid4()))
    prospect_id: str
    name: str = "default_outreach"
    status: SequenceStatus = SequenceStatus.draft
    steps: List[SequenceStep] = Field(default_factory=list)
    unsubscribe_token: str = Field(default_factory=lambda: str(uuid4()))
    created_at: datetime = Field(default_factory=datetime.utcnow)
