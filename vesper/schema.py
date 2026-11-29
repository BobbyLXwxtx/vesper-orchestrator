"""Core data schemas from the Vesper Autonomous Enterprise OS Agent API Standard."""

from __future__ import annotations
from datetime import datetime
from enum import Enum
from typing import Any, Dict, List, Optional
from uuid import uuid4

from pydantic import BaseModel, Field


def new_id() -> str:
    return str(uuid4())


class Priority(str, Enum):
    critical = "critical"
    high = "high"
    medium = "medium"
    low = "low"


class TaskStatus(str, Enum):
    pending = "pending"
    running = "running"
    completed = "completed"
    failed = "failed"
    cancelled = "cancelled"


class AgentMessage(BaseModel):
    """Standard inter-agent communication envelope."""
    objective: str
    constraints: List[str] = Field(default_factory=list)
    required_inputs: List[str] = Field(default_factory=list)
    deliverables: List[str] = Field(default_factory=list)
    confidence_score: float = 0.0
    recommended_actions: List[str] = Field(default_factory=list)
    dependencies: List[str] = Field(default_factory=list)


class Task(BaseModel):
    task_id: str = Field(default_factory=new_id)
    objective: str
    priority: Priority = Priority.medium
    status: TaskStatus = TaskStatus.pending
    owner_agent: Optional[str] = None
    requesting_agent: Optional[str] = None
    created_at: datetime = Field(default_factory=datetime.utcnow)
    updated_at: datetime = Field(default_factory=datetime.utcnow)
    dependencies: List[str] = Field(default_factory=list)
    context: Dict[str, Any] = Field(default_factory=dict)
    constraints: Dict[str, Any] = Field(default_factory=dict)
    artifacts: List[Dict[str, Any]] = Field(default_factory=list)
    score: float = 0.0


class AgentResult(BaseModel):
    task_id: str
    status: TaskStatus
    confidence: float
    result: Dict[str, Any] = Field(default_factory=dict)
    recommendations: List[str] = Field(default_factory=list)
    cost: float = 0.0
    execution_time_ms: int = 0
    reasoning: Optional[str] = None


class Decision(BaseModel):
    decision_id: str = Field(default_factory=new_id)
    agent_id: str
    decision_type: str
    summary: str
    reasoning: str
    confidence: float
    impact_score: float = 0.0
    risk_score: float = 0.0
    approval_required: bool = False
    timestamp: datetime = Field(default_factory=datetime.utcnow)
