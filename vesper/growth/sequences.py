"""Email outreach sequences — draft/queue with compliance hooks.

Commercial email must follow applicable law (e.g. CAN-SPAM in the US):
accurate header/from, physical address in commercial mail, working opt-out.
This module drafts and schedules; sending only occurs when explicitly enabled
via SMTP env and process_due_emails(send=True).
"""

from __future__ import annotations

import os
import smtplib
from datetime import datetime, timedelta
from email.message import EmailMessage
from typing import Any, Dict, List, Optional

from .models import (
    EmailSequence,
    Prospect,
    SequenceStatus,
    SequenceStep,
    SequenceStepStatus,
)

SEQUENCE_TEMPLATES: Dict[str, List[Dict[str, Any]]] = {
    "pain_solution_3": [
        {
            "delay_days": 0,
            "subject": "Idea for {company}",
            "body": (
                "Hi{name_part},\n\n"
                "Noticed {company} may be dealing with {pain}.\n\n"
                "We help teams with {offer} so less time goes to manual admin.\n\n"
                "Open to a 15-minute walkthrough this week?\n\n"
                "{signature}\n"
                "{unsubscribe_block}"
            ),
        },
        {
            "delay_days": 3,
            "subject": "Re: Idea for {company}",
            "body": (
                "Hi{name_part},\n\n"
                "Quick follow-up in case the earlier note got buried.\n\n"
                "Happy to share a short example of how similar teams cut intake overhead.\n\n"
                "Worth a look?\n\n"
                "{signature}\n"
                "{unsubscribe_block}"
            ),
        },
        {
            "delay_days": 7,
            "subject": "Should I close the loop?",
            "body": (
                "Hi{name_part},\n\n"
                "Last note from me — don't want to clutter your inbox.\n\n"
                "If {pain} is still a priority, I can send a one-pager; otherwise I'll assume timing is off.\n\n"
                "{signature}\n"
                "{unsubscribe_block}"
            ),
        },
    ],
}


def _render(template: str, **kwargs: str) -> str:
    out = template
    for key, value in kwargs.items():
        out = out.replace("{" + key + "}", value)
    return out


def build_sequence_for_prospect(
    prospect: Prospect,
    *,
    template_name: str = "pain_solution_3",
    offer: str = "AI intake automation",
    from_name: str = "Founder",
    physical_address: str = "",
    start_at: Optional[datetime] = None,
) -> EmailSequence:
    if template_name not in SEQUENCE_TEMPLATES:
        raise ValueError(
            f"unknown template {template_name!r}; use one of {sorted(SEQUENCE_TEMPLATES)}"
        )
    start = start_at or datetime.utcnow()
    name_part = f" {prospect.decision_maker.split()[0]}" if prospect.decision_maker else ""
    pain = prospect.pain_hint or "manual admin overhead"
    unsub = (
        "If you prefer not to hear from us, reply STOP or use the opt-out link in your CRM."
    )
    address_line = physical_address or os.getenv("SENDER_PHYSICAL_ADDRESS", "")
    signature = from_name
    if address_line:
        signature = f"{from_name}\n{address_line}"

    steps: List[SequenceStep] = []
    elapsed = 0
    for i, raw in enumerate(SEQUENCE_TEMPLATES[template_name]):
        elapsed += int(raw["delay_days"])
        due = start + timedelta(days=elapsed)
        steps.append(
            SequenceStep(
                order=i,
                delay_days=int(raw["delay_days"]),
                subject=_render(
                    raw["subject"],
                    company=prospect.company,
                    name_part=name_part,
                    pain=pain,
                    offer=offer,
                ),
                body=_render(
                    raw["body"],
                    company=prospect.company,
                    name_part=name_part,
                    pain=pain,
                    offer=offer,
                    signature=signature,
                    unsubscribe_block=unsub,
                ),
                status=SequenceStepStatus.due if i == 0 else SequenceStepStatus.pending,
                due_at=due,
            )
        )
    return EmailSequence(
        prospect_id=prospect.prospect_id,
        name=template_name,
        status=SequenceStatus.draft,
        steps=steps,
    )


def activate_sequence(seq: EmailSequence) -> EmailSequence:
    seq.status = SequenceStatus.active
    return seq


def steps_due(
    seq: EmailSequence, *, now: Optional[datetime] = None
) -> List[SequenceStep]:
    if seq.status != SequenceStatus.active:
        return []
    current = now or datetime.utcnow()
    due: List[SequenceStep] = []
    for step in sorted(seq.steps, key=lambda s: s.order):
        if step.status in (SequenceStepStatus.sent, SequenceStepStatus.skipped):
            continue
        if step.due_at and step.due_at <= current:
            step.status = SequenceStepStatus.due
            due.append(step)
        else:
            break
    return due


def mark_sent(step: SequenceStep, *, when: Optional[datetime] = None) -> None:
    step.status = SequenceStepStatus.sent
    step.sent_at = when or datetime.utcnow()


def send_smtp(
    *,
    to_email: str,
    subject: str,
    body: str,
    from_email: Optional[str] = None,
) -> Dict[str, str]:
    host = os.getenv("GROWTH_SMTP_HOST", "")
    port = int(os.getenv("GROWTH_SMTP_PORT", "587"))
    user = os.getenv("GROWTH_SMTP_USER", "")
    password = os.getenv("GROWTH_SMTP_PASSWORD", "")
    sender = from_email or os.getenv("GROWTH_FROM_EMAIL", user)
    if not host or not sender or not to_email:
        raise RuntimeError(
            "SMTP not configured: set GROWTH_SMTP_HOST, GROWTH_FROM_EMAIL, and recipient"
        )
    msg = EmailMessage()
    msg["Subject"] = subject
    msg["From"] = sender
    msg["To"] = to_email
    msg.set_content(body)
    with smtplib.SMTP(host, port, timeout=30) as smtp:
        smtp.starttls()
        if user and password:
            smtp.login(user, password)
        smtp.send_message(msg)
    return {"status": "sent", "to": to_email, "subject": subject}
