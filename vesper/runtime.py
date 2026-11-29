"""Core autonomous execution loop."""

from __future__ import annotations
from typing import List, Dict, Any

from rich.console import Console
from rich.panel import Panel

from .orchestrator import Orchestrator
from .schema import Task, Priority, TaskStatus
from .agent import Agent

console = Console()


class Runtime:
    def __init__(self, orchestrator: Orchestrator):
        self.orchestrator = orchestrator

    def run_objective(self, objective: str, context: Dict[str, Any] | None = None) -> List[Dict]:
        """Run a full multi-step cycle on a high-level objective."""
        console.print(Panel(f"[bold]Objective[/bold]\n{objective}", title="Vesper Runtime"))

        # For MVP we run a simple sequential pipeline using all registered agents
        results = []
        current_context = context or {}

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
                # Feed output forward
                current_context["previous_output"] = result.result.get("output", "")
            else:
                console.print(f"[red]✗ Failed[/red]: {result.result}")

        return results
