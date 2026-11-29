# Vesper Orchestrator

**Minimal real multi-agent orchestration runtime** implementing the core Agent Communication Protocol and execution loop from the Vesper Autonomous Enterprise Operating System.

This is a live, runnable MVP. Not a simulation.

## What it does

- Registers specialized agents with capabilities
- Accepts high-level objectives
- Routes work using the standard message schema
- Runs the Observe → Analyze → Plan → Execute → Verify → Report loop
- Produces structured outputs with confidence scores, recommendations, and audit-friendly logs

## Quick Start

```bash
git clone https://github.com/BobbyLXwxtx/vesper-orchestrator.git
cd vesper-orchestrator
python -m venv .venv
source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -r requirements.txt

# Set your OpenAI-compatible API key
export OPENAI_API_KEY=sk-...

# Run the example multi-agent team
python -m vesper.cli run --objective "Research the top 3 underserved B2B SaaS niches in 2026 and propose one minimal viable product for each"
```

## Project Structure

```
vesper/
  __init__.py
  schema.py          # Agent message, task, and decision schemas
  agent.py           # Base Agent class
  orchestrator.py    # Task routing and coordination
  runtime.py         # Core execution loop
  llm.py             # LLM interface (OpenAI-compatible)
  examples/
    strategy_team.py # Working multi-agent example
cli.py
requirements.txt
pyproject.toml
```

## Commercial Use

- Personal and internal use: free under the license
- Commercial productization, SaaS hosting, or resale of derived systems: open an issue or contact for commercial terms

This repository is the first live product shipped under Vesper. The goal is a real foundation that can be used and monetized.

## Status (2026-11-29)

- Core protocol & schemas: implemented
- Single-process orchestrator: working
- Example agent team: included
- Next: persistent memory, event bus, governance layer, hosted version
