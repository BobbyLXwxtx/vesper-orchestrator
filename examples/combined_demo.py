#!/usr/bin/env python3
"""
Combined demo: Vesper Orchestrator + Forge Risk Layer

Shows continuous decision-making (no pausing) + bond issuance + reputation updates.
"""

from __future__ import annotations
import sys
from pathlib import Path

# Allow running from repo root
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from vesper.orchestrator import Orchestrator
from vesper.runtime import Runtime
from vesper.decision import DecisionAuthority
from vesper.examples.strategy_team import build_strategy_team
from vesper.llm import LLM

try:
    from forge import SQLiteForgeService
    FORGE_AVAILABLE = True
except ImportError:
    FORGE_AVAILABLE = False
    print("Forge not installed – reputation/bonding steps will be skipped.")
    print("Install with: pip install -e ../forge-agent-bond  (or add to PYTHONPATH)")


def main(objective: str = None):
    objective = objective or (
        "Research the top underserved B2B niche for agentic risk tooling "
        "and propose a minimal paid MVP that can generate revenue in 30 days"
    )

    print("=" * 60)
    print("VESPER + FORGE COMBINED DEMO")
    print("=" * 60)

    # 1. Decision Authority (never pause)
    authority = DecisionAuthority()
    authority.register_standard(
        "revenue",
        "Prefer offers that can be sold via Stripe payment link within 14 days",
    )
    authority.set_objectives([
        "Generate real revenue",
        "Keep risk low",
        "Ship minimal viable product fast",
    ])

    # 2. Orchestrator + agents
    llm = LLM()
    orch = Orchestrator()
    for agent in build_strategy_team(llm):
        orch.register(agent)

    runtime = Runtime(orch, decision_authority=authority)

    # 3. Optional Forge risk layer
    forge = None
    if FORGE_AVAILABLE:
        forge = SQLiteForgeService(db_path="forge_demo.db")
        print("\n[Forge] Issuing performance bonds for agents...")
        for agent_id in orch.list_agents():
            bond = forge.issue_bond(
                agent_id=agent_id,
                amount_cents=25000,
                purpose=f"Guarantee quality of work on: {objective[:80]}",
                conditions=["Confidence >= 0.7", "No policy violations"],
            )
            print(f"  Bond {bond.bond_id} issued for {agent_id} (${bond.amount_cents/100:.0f})")

    # 4. Run the autonomous cycle
    print("\n[Vesper] Starting autonomous execution (Decision Authority active)...\n")
    results = runtime.run_objective(objective)

    # 5. Update reputation based on results
    if forge and results:
        print("\n[Forge] Updating reputation from outcomes...")
        for r in results:
            agent_id = r.get("result", {}).get("agent") or "unknown"
            conf = r.get("confidence", 0.5)
            status = r.get("status")
            delta = 0.12 if status == "completed" and conf >= 0.7 else -0.15
            reason = f"Task {status} with confidence {conf:.2f}"
            rep = forge.record_event(agent_id, score_delta=delta, reason=reason)
            risk = forge.compute_risk_score(agent_id)
            print(f"  {agent_id}: reputation={rep.score:.3f}  risk={risk.score:.1f} ({risk.recommendation})")

    print("\n" + "=" * 60)
    print("Demo complete. Assumptions and decisions were logged automatically.")
    if forge:
        print(f"Forge data persisted to forge_demo.db")
    print("=" * 60)


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description="Vesper + Forge combined demo")
    parser.add_argument("--objective", "-o", default=None, help="High-level objective")
    args = parser.parse_args()
    main(args.objective)
