"""
Thin FastAPI surface that exposes Vesper Runtime + Forge.

Run:
  pip install fastapi uvicorn
  uvicorn examples.api_demo:app --reload
"""

from __future__ import annotations
from typing import Optional

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel

from vesper.orchestrator import Orchestrator
from vesper.runtime import Runtime
from vesper.decision import DecisionAuthority
from vesper.examples.strategy_team import build_strategy_team
from vesper.llm import LLM

try:
    from forge import SQLiteForgeService
    forge = SQLiteForgeService(db_path="forge_api.db")
except ImportError:
    forge = None

app = FastAPI(title="Vesper + Forge API", version="0.1.0")

# Shared runtime
authority = DecisionAuthority()
authority.set_objectives(["Generate revenue", "Minimize risk", "Ship fast"])
orch = Orchestrator()
for agent in build_strategy_team(LLM()):
    orch.register(agent)
runtime = Runtime(orch, decision_authority=authority)


class RunRequest(BaseModel):
    objective: str


class BondRequest(BaseModel):
    agent_id: str
    amount_cents: int = 25000
    purpose: str = "Performance guarantee"


@app.get("/")
def root():
    return {
        "service": "Vesper + Forge",
        "agents": orch.list_agents(),
        "forge_available": forge is not None,
    }


@app.post("/run")
def run_objective(req: RunRequest):
    results = runtime.run_objective(req.objective)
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
