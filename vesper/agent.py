"""Base Agent implementing the Vesper communication protocol."""

from __future__ import annotations
import time
from typing import Any, Dict, List, Optional

from .schema import AgentMessage, AgentResult, Task, TaskStatus
from .llm import LLM


class Agent:
    def __init__(
        self,
        agent_id: str,
        role: str,
        capabilities: List[str],
        system_prompt: str,
        llm: Optional[LLM] = None,
    ):
        self.agent_id = agent_id
        self.role = role
        self.capabilities = capabilities
        self.system_prompt = system_prompt
        self.llm = llm or LLM()

    def execute(self, task: Task) -> AgentResult:
        start = time.time()
        messages = [
            {"role": "system", "content": self.system_prompt},
            {
                "role": "user",
                "content": (
                    f"Objective: {task.objective}\n\n"
                    f"Context: {task.context}\n\n"
                    f"Constraints: {task.constraints}\n\n"
                    "Respond with a clear analysis, concrete deliverables, "
                    "confidence (0-1), and recommended next actions."
                ),
            },
        ]

        try:
            raw = self.llm.chat(messages)
            # Very lightweight structured extraction
            confidence = 0.75
            if "confidence" in raw.lower():
                # naive parse attempt
                for token in raw.replace(",", " ").split():
                    try:
                        val = float(token)
                        if 0.0 <= val <= 1.0:
                            confidence = val
                            break
                    except ValueError:
                        continue

            result = AgentResult(
                task_id=task.task_id,
                status=TaskStatus.completed,
                confidence=confidence,
                result={"output": raw, "agent": self.agent_id, "role": self.role},
                recommendations=[],
                execution_time_ms=int((time.time() - start) * 1000),
                reasoning=raw[:500],
            )
            return result
        except Exception as e:
            return AgentResult(
                task_id=task.task_id,
                status=TaskStatus.failed,
                confidence=0.0,
                result={"error": str(e)},
                execution_time_ms=int((time.time() - start) * 1000),
            )
