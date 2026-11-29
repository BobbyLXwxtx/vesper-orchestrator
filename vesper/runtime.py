"""Core autonomous execution loop with Decision Authority (never pause for questions)."""

from __future__ import annotations
from typing import List, Dict, Any, Optional

from rich.console import Console
from rich.panel import Panel

from .orchestrator import Orchestrator
from .schema import Task, Priority, TaskStatus
from .decision import DecisionAuthority

console = Console()


class Runtime:
    def __init__(self, orchestrator: Orchestrator, decision_authority: Optional[DecisionAuthority] = None):
        self.orchestrator = orchestrator
        self.decision = decision_authority or DecisionAuthority()

    def run_objective(self, objective: str, context: Dict[str, Any] | None = None) -> List[Dict]:
        """Run a full multi-step cycle. Missing information is resolved via DecisionAuthority."""
        console.print(Panel(f"[bold]Objective[/bold]\n{objective}", title="Vesper Runtime"))

        # Resolve any ambiguity before agents run
        decision = self.decision.resolve(objective, context)
        console.print(
            f"[dim]Decision level: {decision.level_used.value} | "
            f"confidence={decision.confidence:.2f} | risk={decision.risk_score:.1f}[/dim]"
        )
        if decision.assumptions:
            console.print(f"[yellow]Assumptions logged: {', '.join(decision.assumptions)}[/yellow]")

        results = []
        current_context = context or {}
        current_context["resolved_decision"] = decision.chosen_path
        current_context["decision_level"] = decision.level_used.value

        for agent_id, agent in self.orchestrator.agents.items():
            task = Task(
                objective=objective,
                priority=Priority.high,
                owner_agent=agent_id,
                context=current_context,
            )
            console.print(f"\n[cyan]→ Routing to {agent.role} ({agent_id})[/cyan]")
            result = self.orchestrator.execute_task(task)
            results.append(result.model_dump())

            if result.status == TaskStatus.completed:
                console.print(f"[green]✓ Completed[/green] (confidence={result.confidence:.2f})")
                current_context["previous_output"] = result.result.get("output", "")
            else:
                console.print(f"[red]✗ Failed[/red]: {result.result}")

        return results
