# Vesper Orchestrator

**Minimal real multi-agent orchestration runtime** implementing the core Agent Communication Protocol and execution loop from the Vesper Autonomous Enterprise Operating System.

This is a live, runnable MVP. Not a simulation.

## What it does

- Registers specialized agents with capabilities
- Accepts high-level objectives
- Routes work using the standard message schema
- Runs the Observe → Analyze → Plan → Execute → Verify → Report loop
- **Decision Authority + Confidence & Risk Threshold Engine** – every objective is scored (confidence, risk, impact, cost, policy) and routed through the autonomous execution matrix: execute / validate / consensus / executive_review / escalate / reject
- **Revenue Swarm** – lead scoring → qualification → opportunity → proposal → discount policy → contract gates (approved products/templates only)
- Agents only auto-run on `execute` or `validate`; everything else returns a review package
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

# Revenue pipeline (no invented customers — policy-gated scoring only)
python -m vesper.cli revenue pipeline --name "Acme Robotics" --industry manufacturing

# Combined demo with Forge (bonds + reputation)
python examples/combined_demo.py

# Thin FastAPI surface
pip install fastapi uvicorn
uvicorn examples.api_demo:app --reload

# Score only (no agents)
curl -X POST http://127.0.0.1:8000/score -H 'Content-Type: application/json' \
  -d '{"objective":"Update dashboard logging docs"}'

# Create a gated lead
curl -X POST http://127.0.0.1:8000/revenue/leads -H 'Content-Type: application/json' \
  -d '{"name":"Acme Robotics","industry":"manufacturing","signals":{"growth":80,"tech_fit":85,"funding":70}}'
```

## Project Structure

```
vesper/
  decision.py        # hierarchy + confidence/risk threshold engine
  scoring.py         # dynamic penalties & risk adjustments
  runtime.py         # gates on recommendation matrix
  revenue/           # lead → close swarm (policies, events, swarm)
  examples/
    strategy_team.py
examples/
  combined_demo.py
  api_demo.py
tests/
  test_decision.py
  test_revenue.py
```

## Revenue Swarm gates

| Stage | Min confidence | Max risk |
|-------|----------------|----------|
| Lead creation | 90 | 20 |
| Outreach | 95 | 10 |
| Qualification | 90 | 20 |
| Proposal | 95 | 15 |
| Negotiation | 90 | 25 |
| Contract | 99 | 5 |

Discount policy: 0–10% auto · 10–20% manager · 20–30% director · 30%+ executive.  
Products/templates outside the approved catalog are rejected.

## Commercial License & Pricing

| Tier | Price | Rights |
|------|-------|--------|
| **Open / Personal** | Free | Personal projects, internal evaluation, non-commercial use |
| **Vesper Pro** | **$49 / month** | Full commercial use, SaaS hosting rights, priority support, early access to hosted runtime features |

### Buy Vesper Pro (Live)

**Stripe Payment Link (live mode):**  
https://buy.stripe.com/bJe5kEcfQ9qJdB0dmv3Je00

## Launch scope (2026-12-03)

What is public tonight: the landing site, these repositories, and the Stripe Pro license checkout.

What is **not** production: the FastAPI demo. Do not expose it to the internet. Writes stay disabled unless `VESPER_API_KEY` is set, and even then it is a single-process SQLite demo with no SLA.

- Decision engine, revenue gates, and pytest CI: in repo
- Deals are not marked closed-won until `paid=True` after a real Stripe charge
- Public site: https://bobbylxwxtx.github.io/vesper-landing/ (Terms and Privacy linked)
- Forge: sibling repo, local SQLite


## Stripe webhook

`POST /stripe/webhook` verifies `Stripe-Signature` with `STRIPE_WEBHOOK_SECRET`. It does not use `VESPER_API_KEY`.

Checkout URLs include `client_reference_id=<opportunity_id>`. A `checkout.session.completed` event with `payment_status=paid` closes that opportunity. Anything else is ignored. The same Stripe event id is stored once.

Point Stripe at a host you control. This demo is still not a public API.

## Tests

```bash
pip install pytest
PYTHONPATH=. pytest
```
