"""$0 Growth Swarm — research → content → distribute → prospects → outreach → revenue handoff.

No paid ads. Publish and send stay draft/approve gated unless policy opens a channel.
"""

from __future__ import annotations

from typing import Any, Dict, List, Optional

from ..decision import DecisionAuthority
from .models import (
    Channel,
    ContentKind,
    ContentPiece,
    ContentStatus,
    GrowthMetrics,
    NicheInsight,
    OutreachMessage,
    Prospect,
)
from .policies import (
    APPROVED_OUTREACH_FORMULAS,
    CONTENT_FLYWHEEL,
    channel_allowed,
    may_auto_publish,
    spend_allowed,
)


class GrowthSwarm:
    """Founder-scale growth loop coordinated by DecisionAuthority."""

    def __init__(self, authority: Optional[DecisionAuthority] = None) -> None:
        self.authority = authority or DecisionAuthority()
        self.insights: Dict[str, NicheInsight] = {}
        self.content: Dict[str, ContentPiece] = {}
        self.prospects: Dict[str, Prospect] = {}
        self.outreach: Dict[str, OutreachMessage] = {}
        self._leads_handed_off = 0
        self.authority.set_objectives(
            [
                "Acquire customers without advertising spend",
                "Maximize leads per day from organic channels",
                "Protect brand and compliance",
            ]
        )
        self.authority.register_playbook(
            "outreach",
            "Use only approved formulas; drafts require review before send.",
        )
        self.authority.register_policy(
            "paid_media",
            "Paid advertising spend is forbidden in $0 growth mode (cap=0).",
        )

    def research_niche(
        self,
        niche: str,
        pain: str,
        *,
        urgency: str = "high",
        buyers: str = "",
        competitors: Optional[List[str]] = None,
        sources: Optional[List[str]] = None,
        confidence: float = 80.0,
    ) -> NicheInsight:
        decision = self.authority.resolve(
            f"Validate niche {niche} pain {pain}",
            {"validation_success": confidence, "agent_agreement": 85.0},
        )
        insight = NicheInsight(
            niche=niche,
            pain=pain,
            urgency=urgency,
            buyers=buyers,
            competitors=list(competitors or []),
            confidence=min(100.0, max(0.0, confidence)),
            sources=list(sources or []),
        )
        if decision.recommendation.value == "reject":
            insight.confidence = min(insight.confidence, 40.0)
        self.insights[insight.insight_id] = insight
        return insight

    def create_content(
        self,
        kind: ContentKind,
        channel: Channel,
        title: str,
        body: str,
        *,
        niche: str = "",
        parent_id: Optional[str] = None,
    ) -> ContentPiece:
        if not channel_allowed(channel):
            raise ValueError(f"channel {channel.value} not allowed in $0 stack")
        piece = ContentPiece(
            kind=kind,
            channel=channel,
            title=title,
            body=body,
            niche=niche,
            parent_id=parent_id,
            status=ContentStatus.draft,
        )
        if may_auto_publish(channel):
            gate = self.authority.resolve(
                f"Publish {kind.value} on {channel.value}: {title[:80]}",
                {"validation_success": 90.0},
            )
            if gate.recommendation.value == "execute" and gate.confidence >= 90:
                piece.status = ContentStatus.published
        self.content[piece.content_id] = piece
        return piece

    def expand_flywheel(self, source: ContentPiece) -> List[ContentPiece]:
        children: List[ContentPiece] = []
        for kind in CONTENT_FLYWHEEL.get(source.kind, []):
            channel = {
                ContentKind.linkedin_post: Channel.linkedin,
                ContentKind.x_thread: Channel.x,
                ContentKind.reddit_post: Channel.reddit,
                ContentKind.video_script: Channel.blog,
                ContentKind.email_outreach: Channel.email,
            }.get(kind, source.channel)
            child = self.create_content(
                kind,
                channel,
                title=f"{kind.value}: {source.title}"[:120],
                body=f"[Derived from {source.content_id}]\n\n{source.body[:2000]}",
                niche=source.niche,
                parent_id=source.content_id,
            )
            children.append(child)
        return children

    def add_prospect(
        self,
        company: str,
        *,
        decision_maker: str = "",
        role: str = "",
        email: str = "",
        linkedin_url: str = "",
        source: str = "manual",
        pain_hint: str = "",
        score: float = 50.0,
    ) -> Prospect:
        p = Prospect(
            company=company,
            decision_maker=decision_maker,
            role=role,
            email=email,
            linkedin_url=linkedin_url,
            source=source,
            pain_hint=pain_hint,
            score=score,
        )
        self.prospects[p.prospect_id] = p
        return p

    def draft_outreach(
        self,
        prospect: Prospect,
        *,
        channel: Channel = Channel.email,
        formula: str = "pain_solution_proof_call",
        offer: str = "AI intake automation for small firms",
    ) -> OutreachMessage:
        if not channel_allowed(channel):
            raise ValueError(f"channel {channel.value} not allowed")
        if formula not in APPROVED_OUTREACH_FORMULAS:
            raise ValueError(f"formula {formula!r} not approved")
        if not spend_allowed(0):
            raise ValueError("spend policy blocked")
        pain = prospect.pain_hint or "manual admin overhead"
        body = (
            f"Saw {prospect.company} likely deals with {pain}.\n\n"
            f"We help teams with {offer}.\n\n"
            f"Teams like yours often cut admin time materially after a short pilot.\n\n"
            f"Worth a 15-minute walkthrough?"
        )
        msg = OutreachMessage(
            prospect_id=prospect.prospect_id,
            channel=channel,
            subject=f"Quick idea for {prospect.company}",
            body=body,
            formula=formula,
            status=ContentStatus.draft,
        )
        self.outreach[msg.message_id] = msg
        prospect.status = "contacted"
        return msg

    def handoff_to_revenue(
        self,
        prospect: Prospect,
        revenue_swarm: Any,
        *,
        signals: Optional[Dict[str, float]] = None,
    ) -> Dict[str, Any]:
        from vesper.revenue.models import Account

        account = Account(
            name=prospect.company,
            industry=prospect.role or "",
        )
        sigs = dict(signals or {})
        sigs.setdefault("growth", max(40.0, prospect.score))
        sigs.setdefault("tech_fit", 70.0)
        lead = revenue_swarm.create_lead(
            account,
            source=f"growth:{prospect.source}",
            signals=sigs,
        )
        prospect.status = "qualified"
        self._leads_handed_off += 1
        return {
            "prospect_id": prospect.prospect_id,
            "lead_id": lead.lead_id,
            "account_id": account.account_id,
            "status": "handed_off",
        }

    def metrics(self) -> GrowthMetrics:
        return GrowthMetrics(
            insights=len(self.insights),
            content_drafts=sum(
                1 for c in self.content.values() if c.status == ContentStatus.draft
            ),
            content_published=sum(
                1 for c in self.content.values() if c.status == ContentStatus.published
            ),
            prospects=len(self.prospects),
            outreach_drafts=sum(
                1 for o in self.outreach.values() if o.status == ContentStatus.draft
            ),
            leads_handed_off=self._leads_handed_off,
        )

    def week1_playbook(self, niche: str, pain: str) -> Dict[str, Any]:
        insight = self.research_niche(niche, pain, urgency="high", confidence=85.0)
        pillar = self.create_content(
            ContentKind.blog_article,
            Channel.blog,
            title=f"How {niche} cut costs around {pain}",
            body=f"Problem: {pain}\n\nAudience: {niche}\n\nApproach: AI agents on intake and follow-up.",
            niche=niche,
        )
        derivatives = self.expand_flywheel(pillar)
        return {
            "insight_id": insight.insight_id,
            "pillar_id": pillar.content_id,
            "derivatives": len(derivatives),
            "metrics": self.metrics().model_dump(),
        }
