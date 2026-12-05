"""Autonomous email outreach runner.

Enables hands-off processing of *email sequences only* when explicitly armed.
Does not automate LinkedIn, X DMs, or any channel that violates platform terms.

Arming requires:
  GROWTH_AUTONOMOUS=1
  GROWTH_SMTP_* configured
  prospects with email addresses
  active sequences

Safety:
  GROWTH_DAILY_SEND_CAP (default 30)
  opt-out / cancelled sequences skipped
  paid ads remain forbidden
"""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, Dict, List, Optional

from .models import SequenceStatus, SequenceStepStatus
from .sequences import mark_sent, send_smtp, steps_due
from .swarm import GrowthSwarm


def autonomous_armed() -> bool:
    return os.getenv("GROWTH_AUTONOMOUS", "").strip() in {"1", "true", "yes", "on"}


def daily_send_cap() -> int:
    try:
        return max(0, int(os.getenv("GROWTH_DAILY_SEND_CAP", "30")))
    except ValueError:
        return 30


@dataclass
class AutonomousReport:
    armed: bool
    sent: int = 0
    failed: int = 0
    skipped: int = 0
    capped: bool = False
    details: List[Dict[str, Any]] = field(default_factory=list)

    def as_dict(self) -> Dict[str, Any]:
        return {
            "armed": self.armed,
            "sent": self.sent,
            "failed": self.failed,
            "skipped": self.skipped,
            "capped": self.capped,
            "details": self.details,
        }


class AutonomousOutreach:
    """Run due email sequence steps without per-message human approval."""

    def __init__(self, growth: GrowthSwarm) -> None:
        self.growth = growth
        self._sent_today: int = 0
        self._day_key: str = ""

    def _roll_day(self, now: datetime) -> None:
        key = now.strftime("%Y-%m-%d")
        if key != self._day_key:
            self._day_key = key
            self._sent_today = 0

    def enroll(
        self,
        prospect_id: str,
        *,
        template_name: str = "pain_solution_3",
        offer: str = "AI intake automation",
        auto_activate: bool = True,
    ) -> Dict[str, Any]:
        prospect = self.growth.prospects.get(prospect_id)
        if not prospect:
            raise ValueError(f"unknown prospect {prospect_id}")
        if not prospect.email:
            raise ValueError("prospect has no email; cannot enroll in autonomous email")
        seq = self.growth.create_email_sequence(
            prospect,
            template_name=template_name,
            offer=offer,
            activate=auto_activate,
        )
        return {
            "sequence_id": seq.sequence_id,
            "status": seq.status.value,
            "steps": len(seq.steps),
            "autonomous": autonomous_armed(),
        }

    def enroll_all_with_email(
        self,
        *,
        template_name: str = "pain_solution_3",
        offer: str = "AI intake automation",
    ) -> List[Dict[str, Any]]:
        out: List[Dict[str, Any]] = []
        for p in self.growth.prospects.values():
            if not p.email or p.status == "discarded":
                continue
            active = [
                s
                for s in self.growth.sequences.values()
                if s.prospect_id == p.prospect_id and s.status == SequenceStatus.active
            ]
            if active:
                continue
            out.append(
                self.enroll(
                    p.prospect_id,
                    template_name=template_name,
                    offer=offer,
                    auto_activate=True,
                )
            )
        return out

    def tick(self, *, now: Optional[datetime] = None, force: bool = False) -> AutonomousReport:
        current = now or datetime.utcnow()
        self._roll_day(current)
        armed = autonomous_armed() or force
        report = AutonomousReport(armed=armed)
        if not armed:
            report.details.append(
                {
                    "status": "disarmed",
                    "hint": "Set GROWTH_AUTONOMOUS=1 and SMTP env to enable sending",
                }
            )
            for item in self.growth.list_due_emails(now=current):
                report.skipped += 1
                report.details.append(
                    {
                        "status": "would_send",
                        "sequence_id": item["sequence_id"],
                        "subject": item["step"].subject,
                    }
                )
            return report

        cap = daily_send_cap()
        for seq in list(self.growth.sequences.values()):
            if seq.status != SequenceStatus.active:
                continue
            prospect = self.growth.prospects.get(seq.prospect_id)
            if not prospect or not prospect.email:
                report.skipped += 1
                continue
            if prospect.status == "discarded":
                seq.status = SequenceStatus.cancelled
                report.skipped += 1
                continue
            for step in steps_due(seq, now=current):
                if self._sent_today >= cap:
                    report.capped = True
                    report.details.append(
                        {"status": "capped", "cap": cap, "sent_today": self._sent_today}
                    )
                    return report
                try:
                    send_smtp(
                        to_email=prospect.email,
                        subject=step.subject,
                        body=step.body,
                    )
                    mark_sent(step, when=current)
                    self._sent_today += 1
                    report.sent += 1
                    prospect.status = "contacted"
                    report.details.append(
                        {
                            "status": "sent",
                            "to": prospect.email,
                            "subject": step.subject,
                            "sequence_id": seq.sequence_id,
                            "step_id": step.step_id,
                        }
                    )
                except Exception as exc:
                    step.status = SequenceStepStatus.failed
                    report.failed += 1
                    report.details.append(
                        {
                            "status": "failed",
                            "error": str(exc),
                            "sequence_id": seq.sequence_id,
                        }
                    )
            if seq.steps and all(
                s.status == SequenceStepStatus.sent for s in seq.steps
            ):
                seq.status = SequenceStatus.completed
        return report


def run_autonomous_once(growth: GrowthSwarm, **kwargs: Any) -> Dict[str, Any]:
    return AutonomousOutreach(growth).tick(**kwargs).as_dict()
