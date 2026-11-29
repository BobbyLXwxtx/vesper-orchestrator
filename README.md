# Vesper Orchestrator

**Minimal real multi-agent orchestration runtime** implementing the core Agent Communication Protocol and execution loop from the Vesper Autonomous Enterprise Operating System.

This is a live, runnable MVP. Not a simulation.

## What it does

- Registers specialized agents with capabilities
- Accepts high-level objectives
- Routes work using the standard message schema
- Runs the Observe → Analyze → Plan → Execute → Verify → Report loop
- **Decision Authority Framework** – agents never pause for questions; missing info is resolved via standards, ADRs, precedent, playbooks, policies, objectives, or safe defaults, with every assumption logged
- Produces structured outputs with confidence scores, recommendations, and audit-friendly logs

## Quick Start

```bash
git clone https://github.com/BobbyLXwxtx/vesper-orchestrator.git
cd vesper-orchestrator
python -m venv .venv
source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -r requirements.txt

export OPENAI_API_KEY=sk-...

# Basic run
python -m vesper.cli run --objective "Research the top 3 underserved B2B SaaS niches in 2026 and propose one minimal viable product for each"

# Combined demo with Forge (bonds + reputation)
python examples/combined_demo.py

# Thin FastAPI surface
pip install fastapi uvicorn
uvicorn examples.api_demo:app --reload
```

## Project Structure

```
vesper/
  __init__.py
  schema.py
  agent.py
  orchestrator.py
  runtime.py         # now wired to DecisionAuthority
  decision.py        # Decision Authority + Assumption Registry
  llm.py
  examples/
    strategy_team.py
examples/
  combined_demo.py   # Orchestrator + Forge together
  api_demo.py        # FastAPI surface
```

## Commercial License & Pricing

| Tier | Price | Rights |
|------|-------|--------|
| **Open / Personal** | Free | Personal projects, internal evaluation, non-commercial use |
| **Vesper Pro** | **$49 / month** | Full commercial use, SaaS hosting rights, priority support, early access to hosted runtime features |

### Buy Vesper Pro (Live)

**Stripe Payment Link (live mode):**  
https://buy.stripe.com/bJe5kEcfQ9qJdB0dmv3Je00

## Status (2026-11-29)

- Core protocol & schemas: implemented
- Decision Authority Framework (never pause): live
- Single-process orchestrator: working
- Combined CLI + FastAPI demos with Forge: live
- Commercial pricing + **live** Stripe payment link: active
- Forge (bonds, reputation, SQLite persistence): live in sibling repo
