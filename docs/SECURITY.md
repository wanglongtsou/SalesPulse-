# Security Model & Threat Controls (`SECURITY.md`)

SalesPulse is a portfolio demonstration using **exclusively synthetic data (USD)** and **publicly licensed UCI Online Retail II data (GBP, CC BY 4.0)**. It is not enterprise-certified or intended for confidential customer records without independent security review.

## Core Safeguards
- **Representative Ownership (IDOR Prevention):** `apps/api/auth/session.py` derives `sales_rep_id` strictly from the verified signed `HttpOnly; SameSite=Lax` cookie (`itsdangerous.URLSafeTimedSerializer`). Client-supplied `rep_id` parameters are ignored. Requesting another representative's customer returns `404`.
- **Isolated Demo Action Overlays:** In `demo` mode, simulated status updates and notes are stored solely in a bounded per-session in-memory `OrderedDict` (never modifying shared persistent records).
- **Physical Ground-Truth Firewall:** Simulation labels reside exclusively in PostgreSQL schema `sim_truth` and `data/raw/synthetic/simulation_ground_truth.*`. `scripts/export_demo.py` explicitly excludes and asserts absence of `customer_events`, `users`, `audit_logs`, and `rep_notes`.
- **SQL Injection & XSS:** Parameterized SQLAlchemy ORM queries only; React auto-escaping; strict Pydantic v2 validation on inputs and statuses.
- **Secrets:** `.env` is gitignored. Never commit credentials or real session keys.
