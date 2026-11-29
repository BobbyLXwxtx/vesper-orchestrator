"""Core autonomous execution loop with Decision Authority threshold engine."""

from __future__ import annotations

from typing import Any, Dict, List, Optional

from rich.console import Console
from rich.panel import Panel

from .decision import DecisionAuthority, Recommendation
from .orchestrator import Orchestrator
from .schema import Priority, Task, TaskStatus

console = Console()


class Runtime:
    def __init__(
        self,
        orchestrator: Orchestrator,
        decision_authority: Optional[DecisionAuthority] = None,
    ):
        self.orchestrator = orchestrator
        self.decision = decision_authority or DecisionAuthority()

    def run_objective(
        self,
        objective: str,
        context: Dict[str, Any] | None = None,
    ) -> List[Dict]:
        """Score the objective, gate on the execution matrix, then run agents when allowed."""
        console.print(Panel(f"[bold]Objective[/bold]\n{objective}", title="Vesper Runtime"))

        current_context = dict(context or {})
        decision = self.decision.resolve(objective, current_context)

        console.print(
            f"[dim]level={decision.level_used.value} | "
            f"confidence={decision.confidence:.1f} ({decision.confidence_level}) | "
            f"risk={decision.risk:.1f} ({decision.risk_level}) | "
            f"recommendation={decision.recommendation.value}[/dim]"
        )
        if decision.assumptions:
            console.print(
                f"[yellow]Assumptions logged: {', '.join(decision.assumptions)}[/yellow]"
            )

        # Gate: only execute/validate auto-run agents. Everything else returns a package.
        if not self.decision.may_auto_execute(decision):
            console.print(
                f"[bold red]{decision.recommendation.value.upper()}[/bold red] — "
                "agents not started; review package returned."
            )
            return [
                {
                    "status": decision.recommendation.value,
                    "decision": decision.model_dump(mode="json"),
                }
            ]

        if decision.recommendation == Recommendation.validate:
            console.print(
                "[cyan]Autonomous with validation — executing under audit.[/cyan]"
            )

        current_context["resolved_decision"] = decision.chosen_path
        current_context["decision_level"] = decision.level_used.value
        current_context["enterprise_decision"] = decision.model_dump(mode="json")

        results: List[Dict] = []
        for agent_id, agent in self.orchestrator.agents.items():
            task = Task(
                objective=objective,
                priority=Priority.high,
                owner_agent=agent_id,
                context=current_context,
            )
            console.print(f"\n[cyan]→ Routing to {agent.role} ({agent_id})[/cyan]")
            result = self.orchestrator.execute_task(task)
            payload = result.model_dump()
            payload["decision_recommendation"] = decision.recommendation.value
            results.append(payload)

            if result.status == TaskStatus.completed:
                console.print(
                    f"[green]✓ Completed[/green] (confidence={result.confidence:.2f})"
                )
                current_context["previous_output"] = result.result.get("output", "")
            else:
                console.print(f"[red]✗ Failed[/red]: {result.result}")

        return results
