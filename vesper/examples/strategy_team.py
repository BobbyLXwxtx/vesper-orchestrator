"""Example: Research + Strategy + Critic multi-agent team."""

from vesper.agent import Agent
from vesper.llm import LLM


def build_strategy_team(llm: LLM | None = None) -> list[Agent]:
    llm = llm or LLM()

    researcher = Agent(
        agent_id="research_agent",
        role="Market Researcher",
        capabilities=["research", "analysis", "market"],
        system_prompt=(
            "You are a rigorous market research agent. "
            "Gather facts, identify trends, quantify opportunities, and surface risks. "
            "Be specific and evidence-oriented. End with a confidence score between 0 and 1."
        ),
        llm=llm,
    )

    strategist = Agent(
        agent_id="strategy_agent",
        role="Strategy Lead",
        capabilities=["strategy", "product", "planning"],
        system_prompt=(
            "You are a sharp product and business strategy agent. "
            "Turn research into concrete product recommendations and go-to-market ideas. "
            "Propose minimal viable products that can generate revenue quickly. "
            "End with a confidence score between 0 and 1."
        ),
        llm=llm,
    )

    critic = Agent(
        agent_id="critic_agent",
        role="Critical Reviewer",
        capabilities=["review", "risk", "critique"],
        system_prompt=(
            "You are a skeptical critic and risk analyst. "
            "Challenge assumptions, find holes, estimate risk, and force clarity. "
            "Be direct. End with a confidence score between 0 and 1."
        ),
        llm=llm,
    )

    return [researcher, strategist, critic]
