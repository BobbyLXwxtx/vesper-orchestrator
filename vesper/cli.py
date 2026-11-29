"""Command-line interface for Vesper Orchestrator."""

import click
from rich.console import Console
from rich.json import JSON

from vesper.orchestrator import Orchestrator
from vesper.runtime import Runtime
from vesper.examples.strategy_team import build_strategy_team
from vesper.llm import LLM

console = Console()


@click.group()
def main():
    """Vesper Orchestrator - Minimal multi-agent runtime."""
    pass


@main.command()
@click.option("--objective", "-o", required=True, help="High-level objective for the agent team")
@click.option("--model", default="gpt-4o-mini", help="OpenAI-compatible model name")
def run(objective: str, model: str):
    """Run the default strategy team on an objective."""
    llm = LLM(model=model)
    orch = Orchestrator()
    for agent in build_strategy_team(llm):
        orch.register(agent)

    runtime = Runtime(orch)
    results = runtime.run_objective(objective)

    console.print("\n[bold]Final Results[/bold]")
    for r in results:
        console.print(JSON.from_data(r))


if __name__ == "__main__":
    main()
