"""
Thin FastAPI surface that exposes Vesper Runtime + Forge + Revenue Swarm.

Run:
  pip install fastapi uvicorn cryptography
  uvicorn examples.api_demo:app --reload
"""

from __future__ import annotations

import os
import time
from collections import defaultdict
from typing import Dict, Optional

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field

from vesper.decision import DecisionAuthority
from vesper.examples.strategy_team import build_strategy_team
from vesper.llm import LLM
from vesper.orchestrator import Orchestrator
from vesper.runtime import Runtime
from vesper.revenue import Account, QualificationFramework, RevenueSwarm
from vesper.revenue.checkout_session import CheckoutError, create_checkout_session
from vesper.revenue.paypal_webhook import (
    PayPalSignatureError,
    apply_paypal_event,
    parse_event as parse_paypal_event,
    verify_paypal_signature,
)
from vesper.revenue.stripe_webhook import (
    StripeSignatureError,
    apply_stripe_event,
    parse_event,
    verify_stripe_signature,
)

try:
    from forge import SQLiteForgeService

    forge = SQLiteForgeService(db_path="forge_api.db")
except ImportError:
    forge = None

app = FastAPI(title="Vesper + Forge + Revenue API", version="0.6.0")

_API_KEY = os.getenv("VESPER_API_KEY", "")
_HITS: dict[str, list[float]] = defaultdict(list)


@app.middleware("http")
async def launch_guard(request: Request, call_next):
    """60 requests/minute per IP. Writes stay off until VESPER_API_KEY is set."""
    ip = request.client.host if request.client else "unknown"
    now = time.time()
    window = [t for t in _HITS[ip] if now - t < 60]
    if len(window) >= 60:
        return JSONResponse({"detail": "rate limit exceeded"}, status_code=429)
    window.append(now)
    _HITS[ip] = window
    if request.method != "GET" and request.url.path not in (
        "/stripe/webhook",
        "/paypal/webhook",
    ):
        if not _API_KEY:
            return JSONResponse(
                {"detail": "writes disabled until VESPER_API_KEY is configured"},
                status_code=503,
            )
        if request.headers.get("x-api-key") != _API_KEY:
            return JSONResponse({"detail": "unauthorized"}, status_code=401)
    return await call_next(request)


@app.get("/health")
def health():
    return {
        "ok": True,
        "writes_enabled": bool(_API_KEY),
        "hosted_runtime": False,
        "service": "vesper",
        "checkout_sessions": bool(os.getenv("STRIPE_SECRET_KEY")),
        "stripe_webhooks": bool(os.getenv("STRIPE_WEBHOOK_SECRET")),
        "paypal_webhooks": bool(os.getenv("PAYPAL_WEBHOOK_ID")),
    }


authority = DecisionAuthority()
authority.set_objectives(["Generate revenue", "Minimize risk", "Ship fast"])
orch = Orchestrator()
for agent in build_strategy_team(LLM()):
    orch.register(agent)
runtime = Runtime(orch, decision_authority=authority)
revenue = RevenueSwarm(authority=authority, db_path="revenue_api.db")


class RunRequest(BaseModel):
    objective: str
    tags: list[str] = []


class BondRequest(BaseModel):
    agent_id: str
    amount_cents: int = 25000
    purpose: str = "Performance guarantee"


class ScoreRequest(BaseModel):
    objective: str
    tags: list[str] = []


class LeadRequest(BaseModel):
    name: str
    industry: str = ""
    company_size: Optional[int] = None
    source: str = "api"
    signals: Dict[str, float] = Field(default_factory=dict)


class QualifyRequest(BaseModel):
    lead_id: str
    budget: bool = False
    score: float = 70.0
    timeline_days: Optional[int] = None
    framework: str = "bant"


class OpportunityRequest(BaseModel):
    lead_id: str
    amount_cents: int = 4900
    product: str = "vesper_pro"


class ProposalRequest(BaseModel):
    opportunity_id: str
    template_id: str = "std_proposal_v1"


class DiscountRequest(BaseModel):
    opportunity_id: str
    discount_pct: float


@app.get("/")
def root():
    return {
        "service": "Vesper + Forge + Revenue",
        "agents": orch.list_agents(),
        "forge_available": forge is not None,
        "decision_engine": "confidence_risk_threshold_v1",
        "revenue": revenue.metrics(),
    }


@app.post("/score")
def score_objective(req: ScoreRequest):
    context = {"tags": req.tags} if req.tags else None
    decision = authority.resolve(req.objective, context)
    return decision.model_dump(mode="json")


@app.post("/run")
def run_objective(req: RunRequest):
    context = {"tags": req.tags} if req.tags else None
    results = runtime.run_objective(req.objective, context)
    return {"results": results}


@app.post("/forge/bond")
def issue_bond(req: BondRequest):
    if not forge:
        raise HTTPException(503, "Forge not available")
    bond = forge.issue_bond(
        agent_id=req.agent_id,
        amount_cents=req.amount_cents,
        purpose=req.purpose,
    )
    return bond.model_dump()


@app.get("/forge/risk/{agent_id}")
def get_risk(agent_id: str):
    if not forge:
        raise HTTPException(503, "Forge not available")
    return forge.compute_risk_score(agent_id).model_dump()


@app.get("/forge/assumptions")
def list_assumptions(limit: int = 20):
    if not forge:
        raise HTTPException(503, "Forge not available")
    return [a.model_dump() for a in forge.list_assumptions(limit=limit)]


@app.get("/revenue/metrics")
def revenue_metrics():
    return revenue.metrics()


@app.get("/revenue/events")
def revenue_events(limit: int = 50):
    return [e.model_dump(mode="json") for e in revenue.bus.history[-limit:]]


@app.get("/revenue/leads")
def list_leads():
    return [l.model_dump(mode="json") for l in revenue.leads.values()]


@app.get("/revenue/opportunities")
def list_opportunities():
    return [o.model_dump(mode="json") for o in revenue.opportunities.values()]


@app.post("/revenue/leads")
def create_lead(req: LeadRequest):
    account = Account(
        name=req.name,
        industry=req.industry,
        company_size=req.company_size,
    )
    lead = revenue.create_lead(account, source=req.source, signals=req.signals or None)
    return lead.model_dump(mode="json")


@app.post("/revenue/qualify")
def qualify_lead(req: QualifyRequest):
    lead = revenue.leads.get(req.lead_id)
    if not lead:
        raise HTTPException(404, "lead not found")
    try:
        framework = QualificationFramework(req.framework)
    except ValueError:
        framework = QualificationFramework.bant
    result = revenue.qualify(
        lead,
        framework=framework,
        budget=req.budget,
        score=req.score,
        timeline_days=req.timeline_days,
    )
    return {
        "qualification": result.model_dump(mode="json"),
        "lead": revenue.leads[req.lead_id].model_dump(mode="json"),
    }


@app.post("/revenue/opportunities")
def create_opportunity(req: OpportunityRequest):
    lead = revenue.leads.get(req.lead_id)
    if not lead:
        raise HTTPException(404, "lead not found")
    try:
        opp = revenue.create_opportunity(
            lead, amount_cents=req.amount_cents, product=req.product
        )
    except ValueError as e:
        raise HTTPException(400, str(e)) from e
    return opp.model_dump(mode="json")


@app.post("/revenue/proposals")
def generate_proposal(req: ProposalRequest):
    opp = revenue.opportunities.get(req.opportunity_id)
    if not opp:
        raise HTTPException(404, "opportunity not found")
    try:
        return revenue.generate_proposal(opp, template_id=req.template_id)
    except ValueError as e:
        raise HTTPException(400, str(e)) from e


@app.post("/revenue/discounts")
def request_discount(req: DiscountRequest):
    opp = revenue.opportunities.get(req.opportunity_id)
    if not opp:
        raise HTTPException(404, "opportunity not found")
    return revenue.request_discount(opp, req.discount_pct)


@app.post("/revenue/opportunities/{opportunity_id}/checkout")
def start_checkout(opportunity_id: str):
    """Checkout Session when STRIPE_SECRET_KEY is set. Otherwise the payment link."""
    opp = revenue.opportunities.get(opportunity_id)
    if not opp:
        raise HTTPException(404, "opportunity not found")
    link = revenue.close_won(opp)
    if not os.getenv("STRIPE_SECRET_KEY"):
        return link
    try:
        session = create_checkout_session(opportunity_id=opportunity_id)
    except CheckoutError as exc:
        raise HTTPException(502, str(exc)) from exc
    session["status"] = "awaiting_payment"
    session["fallback_url"] = link["checkout_url"]
    return session


@app.post("/stripe/webhook")
async def stripe_webhook(request: Request):
    """Stripe calls this directly. Auth is the signature, not VESPER_API_KEY."""
    secret = os.getenv("STRIPE_WEBHOOK_SECRET", "")
    payload = await request.body()
    try:
        verify_stripe_signature(payload, request.headers.get("stripe-signature", ""), secret)
        event = parse_event(payload)
        return apply_stripe_event(revenue, event)
    except StripeSignatureError as exc:
        raise HTTPException(400, str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(400, str(exc)) from exc


@app.post("/paypal/webhook")
async def paypal_webhook(request: Request):
    """PayPal calls this directly. Auth is CRC32+RSA signature, not VESPER_API_KEY."""
    webhook_id = os.getenv("PAYPAL_WEBHOOK_ID", "")
    payload = await request.body()
    headers = {k: v for k, v in request.headers.items()}
    try:
        verify_paypal_signature(payload, headers, webhook_id)
        event = parse_paypal_event(payload)
        return apply_paypal_event(revenue, event)
    except PayPalSignatureError as exc:
        raise HTTPException(400, str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(400, str(exc)) from exc


@app.post("/revenue/opportunities/{opportunity_id}/close")
def close_opportunity(opportunity_id: str):
    opp = revenue.opportunities.get(opportunity_id)
    if not opp:
        raise HTTPException(404, "opportunity not found")
    return revenue.close_won(opp)
