"""Minimal OpenAI-compatible LLM client."""

from __future__ import annotations
import os
from typing import List, Dict, Any, Optional

from openai import OpenAI


class LLM:
    def __init__(self, model: str = "gpt-4o-mini", api_key: Optional[str] = None):
        self.model = model
        self.client = OpenAI(api_key=api_key or os.getenv("OPENAI_API_KEY"))

    def chat(self, messages: List[Dict[str, str]], temperature: float = 0.3) -> str:
        response = self.client.chat.completions.create(
            model=self.model,
            messages=messages,
            temperature=temperature,
        )
        return response.choices[0].message.content or ""
