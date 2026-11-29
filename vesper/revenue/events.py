"""In-process revenue event bus topics."""

from __future__ import annotations

from typing import Callable, Dict, List

from .models import RevenueEvent

TOPICS = (
    "lead.created",
    "lead.scored",
    "lead.qualified",
    "outreach.sent",
    "email.opened",
    "call.completed",
    "meeting.booked",
    "opportunity.created",
    "proposal.generated",
    "proposal.viewed",
    "negotiation.started",
    "discount.requested",
    "contract.generated",
    "contract.executed",
    "deal.closed",
    "customer.onboarded",
    "renewal.created",
    "expansion.opportunity",
)


class RevenueEventBus:
    """Minimal pub/sub for revenue stage transitions (Kafka-shaped topics)."""

    def __init__(self) -> None:
        self._subs: Dict[str, List[Callable[[RevenueEvent], None]]] = {}
        self.history: List[RevenueEvent] = []

    def subscribe(self, topic: str, handler: Callable[[RevenueEvent], None]) -> None:
        self._subs.setdefault(topic, []).append(handler)

    def publish(self, topic: str, payload: dict) -> RevenueEvent:
        event = RevenueEvent(topic=topic, payload=payload)
        self.history.append(event)
        for handler in self._subs.get(topic, []):
            handler(event)
        for handler in self._subs.get("*", []):
            handler(event)
        return event
