# Deployment Guide (`DEPLOYMENT.md`)

> Actual public deployment requires explicit user approval.

## Preparing a Public Demo Snapshot
Run locally after training Phase 3 models on PostgreSQL 18:
```powershell
uv run python -m scripts.export_demo
```
This produces `data/demo/salespulse_demo.sqlite` (read-only, physically free of `sim_truth`, `users`, `audit_logs`, and `rep_notes`).

## Option A — Render Free Web Service ($0/month)
Blueprint provided at [render.yaml](../infrastructure/deployment/render.yaml):
- `0.1 CPU`, `512 MB RAM`, `750 free instance hrs/month`
- Spins down after 15 min idle (~20–60s cold start)
- Uses `APP_MODE=demo`, `APP_ENV=production`, and SQLite snapshot

## Option B — Railway Free Plan ($0/month)
- `$5/month` free usage credits (no card required), `1 vCPU`, `0.5 GB RAM`, sleeps after 5–10 min idle.

## Option C — Cloudflare Pages Free (Static Fallback)
- Unlimited static bandwidth/requests; instant CDN. Note: static-only exports do **not** provide genuine server-side authorization enforcement.

## Rollback
Redeploy the previous Git tag or restore the prior versioned `salespulse_demo.sqlite` snapshot and restart the service.
