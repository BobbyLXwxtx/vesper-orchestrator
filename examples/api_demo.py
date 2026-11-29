"""
Thin FastAPI surface that exposes Vesper Runtime + Forge.

Run:
  pip install fastapi uvicorn
  uvicorn examples.api_demo:app --reload
"""

from __future__ import annotations

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel

from vesper.decision import DecisionAuthority
from vesper.examples.strategy_team import build_strategy_team
from vesper.llm import LLM
from vesper.orchestrator import Orchestrator
from vesper.runtime import Runtime

try:
    from forge import SQLiteForgeService

    forge = SQLiteForgeService(db_path="forge_api.db")
except ImportError:
    forge = None

app = FastAPI(title="Vesper + Forge API", version="0.2.0")

authority = DecisionAuthority()
authority.set_objectives(["Generate revenue", "Minimize risk", "Ship fast"])
orch = Orchestrator()
for agent in build_strategy_team(LLM()):
    orch.register(agent)
runtime = Runtime(orch, decision_authority=authority)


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


@app.get("/")
def root():
    return {
        "service": "Vesper + Forge",
        "agents": orch.list_agents(),
        "forge_available": forge is not None,
        "decision_engine": "confidence_risk_threshold_v1",
    }


@app.post("/score")
def score_objective(req: ScoreRequest):
    """Score an objective without running agents."""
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
\n

@app.get("/forge/assumptions")
def list_assumptions(limit: int = 20):
    if not forge:
        raise HTTPException(503, "Forge not available")
    return [a.model_dump() for a in forge.list_assumptions(limit=limit)]
