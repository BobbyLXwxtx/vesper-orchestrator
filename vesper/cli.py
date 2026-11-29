"""Command-line interface for Vesper Orchestrator."""

import click
from rich.console import Console
from rich.json import JSON
from rich.table import Table

from vesper.orchestrator import Orchestrator
from vesper.runtime import Runtime
from vesper.examples.strategy_team import build_strategy_team
from vesper.llm import LLM
from vesper.revenue import Account, QualificationFramework, RevenueSwarm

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


@main.group()
def revenue():
    """Lead acquisition & sales closing swarm."""
    pass


@revenue.command("lead")
@click.option("--name", required=True)
@click.option("--industry", default="")
@click.option("--size", type=int, default=None)
@click.option("--growth", type=float, default=60.0)
@click.option("--tech-fit", type=float, default=60.0)
@click.option("--funding", type=float, default=40.0)
def revenue_lead(name: str, industry: str, size: int | None, growth: float, tech_fit: float, funding: float):
    """Score an account and create a gated lead."""
    swarm = RevenueSwarm()
    acc = Account(name=name, industry=industry, company_size=size)
    lead = swarm.create_lead(
        acc,
        source="cli",
        signals={
            "growth": growth,
            "tech_fit": tech_fit,
            "funding": funding,
            "size_fit": 60.0,
            "hiring": 50.0,
        },
    )
    console.print(JSON.from_data(lead.model_dump(mode="json")))
    console.print(f"[dim]events={len(swarm.bus.history)} metrics={swarm.metrics()}[/dim]")


@revenue.command("pipeline")
@click.option("--name", required=True)
@click.option("--industry", default="saas")
@click.option("--amount-cents", default=4900, type=int)
@click.option("--product", default="vesper_pro")
def revenue_pipeline(name: str, industry: str, amount_cents: int, product: str):
    """Run lead → qualify → opportunity → proposal on one account (policy-gated)."""
    swarm = RevenueSwarm()
    acc = Account(name=name, industry=industry)
    lead = swarm.create_lead(
        acc,
        source="cli",
        signals={"growth": 85, "hiring": 70, "funding": 80, "tech_fit": 90, "size_fit": 75},
    )
    qual = swarm.qualify(
        lead,
        framework=QualificationFramework.bant,
        budget=True,
        score=92,
        timeline_days=30,
    )
    try:
        opp = swarm.create_opportunity(lead, amount_cents=amount_cents, product=product)
    except ValueError as e:
        console.print(f"[red]{e}[/red]")
        return
    proposal = swarm.generate_proposal(opp)
    discount = swarm.request_discount(opp, 5.0)
    risk = swarm.assess_deal_risk(opp)

    table = Table(title="Revenue pipeline")
    table.add_column("Step")
    table.add_column("Result")
    table.add_row("lead", f"{lead.lead_id} score={lead.account_score} action={lead.recommended_action}")
    table.add_row("qualify", f"{qual.status} score={qual.qualification_score}")
    table.add_row("opportunity", f"{opp.opportunity_id} ${opp.amount_cents/100:.2f}")
    table.add_row("proposal", str(proposal.get("auto")))
    table.add_row("discount", f"{discount['discount_pct']}% → {discount['approver']}")
    table.add_row("risk", f"total={risk.total} win_p={risk.win_probability}")
    console.print(table)
    console.print(JSON.from_data(swarm.metrics()))


if __name__ == "__main__":
    main()
