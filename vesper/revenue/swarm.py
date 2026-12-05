"""Revenue Command Swarm — gated lead → close pipeline.

Does not invent pricing, contracts, or outbound sends.
Scores accounts, applies stage thresholds, emits events, escalates when required.
"""

from __future__ import annotations

from typing import Any, Dict, List, Optional

from ..decision import DecisionAuthority
from .events import RevenueEventBus
from .models import (
    Account,
    AuthorityLevel,
    Contact,
    DealRisk,
    DealStage,
    Lead,
    Opportunity,
    QualificationFramework,
    QualificationResult,
    StageGateDecision,
)
from .policies import (
    APPROVED_CONTRACT_TEMPLATES,
    APPROVED_PRODUCTS,
    APPROVED_PROPOSAL_TEMPLATES,
    discount_approver,
    stage_may_auto,
)
from .persistence import SQLiteRevenueStore
from vesper.revenue.payment_rails import active_checkout_urls, payment_options

# Live Stripe payment links by approved product (real checkout — no simulation)
PRODUCT_CHECKOUT_URLS: Dict[str, str] = {
    "vesper_pro": "https://buy.stripe.com/bJe5kEcfQ9qJdB0dmv3Je00",
}


class RevenueSwarm:
    """CRO-level orchestrator for the revenue factory stages."""

    def __init__(
        self,
        authority: Optional[DecisionAuthority] = None,
        bus: Optional[RevenueEventBus] = None,
        store: Optional[SQLiteRevenueStore] = None,
        db_path: Optional[str] = None,
    ) -> None:
        self.authority = authority or DecisionAuthority()
        self.bus = bus or RevenueEventBus()
        self.store = store or (SQLiteRevenueStore(db_path) if db_path else None)
        self.accounts: Dict[str, Account] = {}
        self.contacts: Dict[str, Contact] = {}
        self.leads: Dict[str, Lead] = {}
        self.opportunities: Dict[str, Opportunity] = {}
        self._product_by_opp: Dict[str, str] = {}
        self._stripe_events: set[str] = set()
        self._paypal_events: set[str] = set()
        self.authority.register_playbook(
            "outreach",
            "Use only approved templates, objections, messaging, and positioning.",
        )
        self.authority.register_playbook(
            "proposal",
            "Generate proposals only from approved pricing and proposal templates.",
        )
        self.authority.register_policy(
            "discount",
            "0-10% auto; 10-20% manager; 20-30% director; 30%+ executive.",
        )
        self.authority.register_standard(
            "contract",
            "Contracts may only use approved template set; no custom legal language.",
        )
        if self.store:
            self._load()

    def _load(self) -> None:
        assert self.store is not None
        data = self.store.load_all()
        self.accounts = data["accounts"]
        self.contacts = data["contacts"]
        self.leads = data["leads"]
        self.opportunities = data["opportunities"]
        self.bus.history = list(data["events"])
        self._stripe_events = set(data.get("stripe_events") or [])
        self._paypal_events = set(data.get("paypal_events") or [])

    def stripe_event_seen(self, event_id: str) -> bool:
        return event_id in self._stripe_events

    def remember_stripe_event(self, event_id: str) -> None:
        self._stripe_events.add(event_id)
        if self.store:
            self.store.save_stripe_event(event_id)

    def paypal_event_seen(self, event_id: str) -> bool:
        return event_id in self._paypal_events

    def remember_paypal_event(self, event_id: str) -> None:
        self._paypal_events.add(event_id)
        if self.store:
            self.store.save_paypal_event(event_id)

    def _persist_account(self, account: Account) -> None:
        self.accounts[account.account_id] = account
        if self.store:
            self.store.save_account(account)

    def _persist_lead(self, lead: Lead) -> None:
        self.leads[lead.lead_id] = lead
        if self.store:
            self.store.save_lead(lead)

    def _persist_opp(self, opp: Opportunity) -> None:
        self.opportunities[opp.opportunity_id] = opp
        if self.store:
            self.store.save_opportunity(opp)

    def _emit(self, topic: str, payload: dict) -> None:
        event = self.bus.publish(topic, payload)
        if self.store:
            self.store.save_event(event)

    def score_account(self, account: Account, signals: Optional[Dict[str, float]] = None) -> Account:
        signals = signals or {}
        growth = float(signals.get("growth", 50.0))
        hiring = float(signals.get("hiring", 40.0))
        funding = float(signals.get("funding", 30.0))
        tech_fit = float(signals.get("tech_fit", 50.0))
        size_fit = float(signals.get("size_fit", 50.0))
        account.account_score = round(
            min(
                100.0,
                growth * 0.25
                + hiring * 0.15
                + funding * 0.20
                + tech_fit * 0.25
                + size_fit * 0.15,
            ),
            2,
        )
        account.buying_probability = round(
            min(100.0, account.account_score * 0.85 + funding * 0.1),
            2,
        )
        self._persist_account(account)
        self._emit(
            "lead.scored",
            {
                "account_id": account.account_id,
                "account_score": account.account_score,
                "buying_probability": account.buying_probability,
            },
        )
        return account

    def score_contact(
        self,
        contact: Contact,
        *,
        influence: float = 50.0,
        authority: AuthorityLevel = AuthorityLevel.unknown,
    ) -> Contact:
        contact.influence_score = round(min(100.0, max(0.0, influence)), 2)
        contact.authority_level = authority
        self.contacts[contact.contact_id] = contact
        if self.store:
            self.store.save_contact(contact)
        return contact

    def gate(
        self,
        stage: DealStage,
        objective: str,
        context: Optional[Dict[str, Any]] = None,
    ) -> StageGateDecision:
        context = dict(context or {})
        decision = self.authority.resolve(objective, context)
        auto, reason = stage_may_auto(stage, decision.confidence, decision.risk)
        if decision.recommendation.value in ("reject", "escalate"):
            auto = False
            rec = decision.recommendation.value
        elif auto:
            rec = "execute"
        else:
            rec = "escalate"
        return StageGateDecision(
            stage=stage,
            confidence=decision.confidence,
            risk=decision.risk,
            auto=auto,
            reason=reason,
            recommendation=rec,
        )

    def create_lead(
        self,
        account: Account,
        *,
        source: str = "manual",
        signals: Optional[Dict[str, float]] = None,
    ) -> Lead:
        account = self.score_account(account, signals)
        gate = self.gate(
            DealStage.lead,
            f"Create lead for account {account.name} industry {account.industry}",
            {"validation_success": 90.0, "agent_agreement": 88.0},
        )
        action = "outreach" if account.account_score >= 70 else "nurture"
        if not gate.auto:
            action = "review"
        lead = Lead(
            account_id=account.account_id,
            source=source,
            status="new" if gate.auto else "held",
            account_score=account.account_score,
            buying_probability=account.buying_probability,
            recommended_action=action,
            confidence=gate.confidence,
            risk=gate.risk,
        )
        self._persist_lead(lead)
        self._emit(
            "lead.created",
            {
                "lead_id": lead.lead_id,
                "account_id": account.account_id,
                "auto": gate.auto,
                "recommended_action": lead.recommended_action,
                "confidence": gate.confidence,
                "risk": gate.risk,
            },
        )
        return lead

    def qualify(
        self,
        lead: Lead,
        *,
        framework: QualificationFramework = QualificationFramework.bant,
        budget: bool = False,
        timeline_days: Optional[int] = None,
        score: float = 70.0,
    ) -> QualificationResult:
        status = "sql" if score >= 80 and budget else ("mql" if score >= 50 else "disqualified")
        result = QualificationResult(
            framework=framework,
            qualification_score=score,
            budget=budget,
            timeline_days=timeline_days,
            status=status,
        )
        gate = self.gate(
            DealStage.qualified,
            f"Qualify lead {lead.lead_id} to opportunity status {status}",
            {"validation_success": min(100.0, score), "agent_agreement": 85.0},
        )
        if result.status == "sql" and gate.auto:
            lead.status = "sql"
            self._emit(
                "lead.qualified",
                {"lead_id": lead.lead_id, "status": "sql", "score": score},
            )
        else:
            lead.status = result.status if result.status != "sql" else "sql_pending_review"
        self._persist_lead(lead)
        return result

    def create_opportunity(
        self,
        lead: Lead,
        *,
        amount_cents: int,
        product: str = "vesper_pro",
        committee: Optional[List[str]] = None,
    ) -> Opportunity:
        if product not in APPROVED_PRODUCTS:
            raise ValueError(
                f"product {product!r} not in approved catalog {sorted(APPROVED_PRODUCTS)}"
            )
        gate = self.gate(
            DealStage.opportunity,
            f"Create opportunity for lead {lead.lead_id} product {product}",
            {"validation_success": 88.0},
        )
        opp = Opportunity(
            account_id=lead.account_id,
            lead_id=lead.lead_id,
            stage=DealStage.opportunity if gate.auto else DealStage.qualified,
            amount_cents=amount_cents,
            buying_committee=list(committee or []),
            close_plan="Standard close plan from approved playbook.",
            win_probability=max(0.0, 100.0 - gate.risk),
            risk=gate.risk,
        )
        self._product_by_opp[opp.opportunity_id] = product
        self._persist_opp(opp)
        self._emit(
            "opportunity.created",
            {
                "opportunity_id": opp.opportunity_id,
                "lead_id": lead.lead_id,
                "amount_cents": amount_cents,
                "product": product,
                "auto": gate.auto,
            },
        )
        return opp

    def generate_proposal(
        self,
        opportunity: Opportunity,
        *,
        template_id: str = "std_proposal_v1",
    ) -> Dict[str, Any]:
        if template_id not in APPROVED_PROPOSAL_TEMPLATES:
            raise ValueError(
                f"template {template_id!r} not approved; "
                f"use one of {sorted(APPROVED_PROPOSAL_TEMPLATES)}"
            )
        gate = self.gate(
            DealStage.proposal,
            f"Generate proposal for opportunity {opportunity.opportunity_id} using {template_id}",
            {"validation_success": 95.0, "agent_agreement": 90.0},
        )
        payload = {
            "opportunity_id": opportunity.opportunity_id,
            "template_id": template_id,
            "amount_cents": opportunity.amount_cents,
            "auto": gate.auto,
            "confidence": gate.confidence,
            "risk": gate.risk,
        }
        if gate.auto:
            opportunity.stage = DealStage.proposal
            self._emit("proposal.generated", payload)
        else:
            payload["status"] = "held_for_review"
        self._persist_opp(opportunity)
        return payload

    def request_discount(self, opportunity: Opportunity, discount_pct: float) -> Dict[str, Any]:
        approver = discount_approver(discount_pct)
        auto = approver == "auto"
        opportunity.discount_pct = discount_pct
        self._persist_opp(opportunity)
        payload = {
            "opportunity_id": opportunity.opportunity_id,
            "discount_pct": discount_pct,
            "approver": approver,
            "auto": auto,
        }
        self._emit("discount.requested", payload)
        return payload

    def assess_deal_risk(
        self,
        opportunity: Opportunity,
        factors: Optional[Dict[str, float]] = None,
    ) -> DealRisk:
        factors = factors or {}
        sponsor = float(factors.get("sponsor", 20.0))
        competition = float(factors.get("competition", 25.0))
        budget = float(factors.get("budget", 20.0))
        timing = float(factors.get("timing", 15.0))
        procurement = float(factors.get("procurement", 15.0))
        total = round(
            min(
                100.0,
                sponsor * 0.25
                + competition * 0.25
                + budget * 0.20
                + timing * 0.15
                + procurement * 0.15,
            ),
            2,
        )
        win = round(max(0.0, 100.0 - total), 2)
        risk = DealRisk(
            sponsor_risk=sponsor,
            competition_risk=competition,
            budget_risk=budget,
            timing_risk=timing,
            procurement_risk=procurement,
            total=total,
            win_probability=win,
        )
        opportunity.risk = total
        opportunity.win_probability = win
        self._persist_opp(opportunity)
        return risk

    def generate_contract(
        self,
        opportunity: Opportunity,
        *,
        template_id: str = "order_form_v1",
    ) -> Dict[str, Any]:
        if template_id not in APPROVED_CONTRACT_TEMPLATES:
            raise ValueError(
                f"contract template {template_id!r} not approved; "
                f"use one of {sorted(APPROVED_CONTRACT_TEMPLATES)}"
            )
        gate = self.gate(
            DealStage.contract,
            f"Generate contract for opportunity {opportunity.opportunity_id} template {template_id}",
            {"validation_success": 99.0, "agent_agreement": 95.0},
        )
        payload = {
            "opportunity_id": opportunity.opportunity_id,
            "template_id": template_id,
            "auto": gate.auto,
            "confidence": gate.confidence,
            "risk": gate.risk,
            "recommendation": gate.recommendation,
        }
        if gate.auto:
            self._emit("contract.generated", payload)
        else:
            payload["status"] = "requires_approval"
        return payload

    def close_won(self, opportunity: Opportunity, *, paid: bool = False) -> Dict[str, Any]:
        """Return checkout URLs. Mark closed-won only after payment is confirmed.

        Callers must not pass paid=True unless a payment rail confirmed paid.
        The public API never sets paid=True.
        """
        product = opportunity.product or self._product_by_opp.get(
            opportunity.opportunity_id, "vesper_pro"
        )
        base = PRODUCT_CHECKOUT_URLS.get(product, "")
        checkout_url = (
            f"{base}{'&' if '?' in base else '?'}client_reference_id={opportunity.opportunity_id}"
            if base
            else ""
        )
        if not paid:
            self._emit(
                "checkout.required",
                {
                    "opportunity_id": opportunity.opportunity_id,
                    "amount_cents": opportunity.amount_cents,
                    "product": product,
                    "checkout_url": checkout_url,
                },
            )
            rails = payment_options(opportunity.opportunity_id)
            return {
                "status": "awaiting_payment",
                "opportunity": opportunity.model_dump(mode="json"),
                "product": product,
                "checkout_url": checkout_url,
                "payment_options": rails,
                "active_rails": active_checkout_urls(opportunity.opportunity_id),
                "note": "Revenue is not recognized until a payment rail confirms paid.",
            }
        opportunity.stage = DealStage.closed_won
        self._persist_opp(opportunity)
        self._emit(
            "deal.closed",
            {
                "opportunity_id": opportunity.opportunity_id,
                "amount_cents": opportunity.amount_cents,
                "outcome": "won",
                "product": product,
                "checkout_url": checkout_url,
            },
        )
        return {
            "status": "closed_won",
            "opportunity": opportunity.model_dump(mode="json"),
            "product": product,
            "checkout_url": checkout_url,
            "note": "Closed only after confirmed payment.",
        }

    def metrics(self) -> Dict[str, Any]:
        stages: Dict[str, int] = {}
        for opp in self.opportunities.values():
            stages[opp.stage.value] = stages.get(opp.stage.value, 0) + 1
        return {
            "accounts": len(self.accounts),
            "contacts": len(self.contacts),
            "leads": len(self.leads),
            "opportunities": len(self.opportunities),
            "events": len(self.bus.history),
            "pipeline_by_stage": stages,
            "sql_leads": sum(1 for l in self.leads.values() if l.status == "sql"),
            "persistent": self.store is not None,
        }
