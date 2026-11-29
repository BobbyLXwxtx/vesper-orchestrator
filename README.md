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

## Commercial License & Pricing

| Tier | Price | Rights |
|------|-------|--------|
| **Open / Personal** | Free | Personal projects, internal evaluation, non-commercial use |
| **Vesper Pro** | **$49 / month** | Full commercial use, SaaS hosting rights, priority support, early access to hosted runtime features |

### Buy Vesper Pro

**Payment link (Stripe test mode):**  
https://buy.stripe.com/test_bJe5kEcfQ9qJdB0dmv3Je00

After purchase you will be redirected back to this repository. For production (live mode) links or annual plans, open an issue or contact the maintainer.

This payment link is currently in **Stripe test mode**. Real charges require switching the Stripe account to live mode and regenerating the link.

## Status (2026-11-29)

- Core protocol & schemas: implemented
- Single-process orchestrator: working
- Example agent team: included
- Commercial pricing + Stripe payment link: live (test mode)
- Next: persistent memory, event bus, governance layer, hosted version, second product (Forge)
