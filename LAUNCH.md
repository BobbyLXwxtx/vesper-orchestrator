# Vesper Production Launch Board

## Executive dashboard

| Metric | Value |
|--------|-------|
| Build completion | ~75% |
| Production readiness | ~60% |
| Revenue-critical features | ~80% (Stripe + landing + webhook code) |
| Launch decision | **READY WITH RISKS** for license sales; API host still required for webhooks |

## P0 blockers

1. Deploy API container to HTTPS host (Render/Fly/Railway)
2. Set `VESPER_API_KEY`, Stripe live secrets
3. Register Stripe webhook → `/stripe/webhook`
4. Smoke: `/health`, authenticated write, webhook

## P2 backlog

Salesforce, LinkedIn automation, growth SQLite, marketing swarm polish

## Deploy

Docker: use root `Dockerfile`. Set env from `.env.example`. Health: `/health`.
