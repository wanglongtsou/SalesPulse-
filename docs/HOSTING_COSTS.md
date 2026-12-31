# Hosting Cost Analysis (`HOSTING_COSTS.md`)

Target initial budget: **$0/month**.

| Provider / Option | Monthly Cost | Key Limits | Cold Start | Notes |
| --- | ---: | --- | --- | --- |
| Render Free Web Service | **$0** | 0.1 CPU, 512 MB RAM, 750 hrs/mo, 5 GB BW | 15m idle (~20–60s) | Primary full-stack choice with read-only SQLite snapshot |
| Railway Free Plan | **$0** | $5/mo credit, 1 vCPU, 0.5 GB RAM | 5–10m idle | Strong alternative; stops when credits exhaust (no surprise bills) |
| Cloudflare Pages Free | **$0** | Unlimited static BW/req, 500 builds/mo | None | Instant static fallback (no server-side auth) |
| Render Starter (Optional Paid) | ~$7/mo | Always-on web service | None | Only consider with explicit approval |
