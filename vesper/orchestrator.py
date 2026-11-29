"""Global Orchestrator - routes tasks to agents."""

from __future__ import annotations
from typing import Dict, List, Optional

from .agent import Agent
from .schema import Task, AgentResult, TaskStatus, Priority


class Orchestrator:
    def __init__(self):
        self.agents: Dict[str, Agent] = {}

    def register(self, agent: Agent) -> None:
        self.agents[agent.agent_id] = agent

    def list_agents(self) -> List[str]:
        return list(self.agents.keys())

    def route(self, task: Task) -> Optional[Agent]:
        """Simple capability-based routing."""
        if task.owner_agent and task.owner_agent in self.agents:
            return self.agents[task.owner_agent]

        # Fallback: pick first available or by simple keyword match
        objective_lower = task.objective.lower()
        for agent in self.agents.values():
            for cap in agent.capabilities:
                if cap.lower() in objective_lower:
                    return agent
        # Default to first registered
        if self.agents:
            return next(iter(self.agents.values()))
        return None

    def execute_task(self, task: Task) -> AgentResult:
        agent = self.route(task)
        if not agent:
            return AgentResult(
                task_id=task.task_id,
                status=TaskStatus.failed,
                confidence=0.0,
                result={"error": "No suitable agent registered"},
            )
        task.owner_agent = agent.agent_id
        task.status = TaskStatus.running
        return agent.execute(task)
