# Lumina Analytics — Production Deployment & Operations Runbook

This document provides step-by-step setup, migration, backup/recovery, incident response, and verification guidance for **Lumina Analytics** (FastAPI + PostgreSQL + Next.js).

---

## 1. Prerequisites

- **Python**: `3.11+`
- **Node.js**: `20+`
- **PostgreSQL**: `15+` or `16+`
- **Optional Containers**: Docker Engine + Docker Compose v2
- **TLS Termination**: Reverse proxy (Nginx, Caddy, AWS ALB, Cloudflare) in production so `SESSION_COOKIE_SECURE=true` functions cleanly over HTTPS.

---

## 2. Environment Configuration

Copy the configuration templates before starting any service:

```bash
cp .env.example .env
cp backend/.env.example backend/.env
```

Generate cryptographically random secrets for `SESSION_SECRET_KEY` and `CSRF_SECRET_KEY` (at least 32 characters; 64 hex recommended):

```bash
python -c "import secrets; print(secrets.token_hex(32))"
```

### Mandatory Production Validation Rules (`ENVIRONMENT=production`)

At startup (`backend/app/core/config.py -> Settings.validate_production_config`), the backend **refuses to start** if any of the following fail in production:

1. `DEBUG` must be `false`.
2. `SESSION_SECRET_KEY` and `CSRF_SECRET_KEY` must not use placeholder/default substrings and must be at least 32 characters (and distinct).
3. `SESSION_COOKIE_SECURE` must be `true`.
4. `DATABASE_URL` must not use default weak credentials (`postgres:1234`, `lumina_pass`).
5. `CORS_ORIGINS` must list explicit origins (`*` wildcard is rejected across all environments).
6. If `EMAIL_PROVIDER=smtp`, `SMTP_HOST` must be configured; if `EMAIL_PROVIDER=resend`, `RESEND_API_KEY` must be configured. With `EMAIL_PROVIDER=mock` no email is delivered and users cannot reset a forgotten password.
7. `FRONTEND_BASE_URL` must be the public `https://` address of the application (links in emails use it).

### Limits to know before scaling out

- The rate limiter and the sign-in lockout count per backend process. With several workers or servers each one counts separately; use a shared store or limit at the reverse proxy as well.
- Analyses run in background threads of the backend process. A run interrupted by a restart can be repeated after `WORKFLOW_STALE_MINUTES` (default 60).

---

## 3. Running Locally (Windows PowerShell)

### Backend + Migrations

```powershell
cd "d:\Projects\V 2 Lumina\backend"
& ".venv\Scripts\python.exe" -m alembic upgrade head
& ".venv\Scripts\python.exe" -m uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload
```

### Frontend (Next.js)

```powershell
cd "d:\Projects\V 2 Lumina"
npm install
npm run dev
```

---

## 4. Running Locally / Staging on Linux or Containers (Docker Compose)

1. Populate root `.env` with strong `POSTGRES_PASSWORD`, `SESSION_SECRET_KEY`, `CSRF_SECRET_KEY`, and your HTTPS domain in `CORS_ORIGINS` and `FRONTEND_BASE_URL`. Leave `NEXT_PUBLIC_API_BASE_URL` empty so that the browser reaches the API through the frontend's own address.
2. Build and start services:

```bash
docker compose up -d --build
```

3. Verify service health:

```bash
curl -sf http://localhost:8000/health/live
curl -sf http://localhost:8000/health/ready
curl -sf http://localhost:3000/api/health
```

4. Behind HTTPS reverse proxy, use [deploy/nginx.conf.example](deploy/nginx.conf.example) as the starting template.

---

## 5. Safe Database Migration Workflow

1. **Before running migrations in production**, take a fresh PostgreSQL dump (Section 6).
2. Check current database revision:
   ```bash
   alembic current
   ```
3. Apply forward migrations:
   ```bash
   alembic upgrade head
   ```
4. Never reset or drop production databases cleanly; write additive migrations for schema updates.

---

## 6. Backup & Disaster Recovery Procedure

### Automated Backups

- **PostgreSQL** (`pg_dump` custom format, compressed, stored off-host in encrypted storage):
  ```bash
  pg_dump -Fc --no-owner -h "$PGHOST" -U "$PGUSER" "$PGDATABASE" > "lumina_pg_$(date +%Y%m%d_%H%M%S).dump"
  ```
- **Lakehouse & Report Artifacts (`STORAGE_LOCAL_ROOT` or S3 bucket)**:
  - Synchronize Bronze/Silver/Gold Parquet artifacts, ML joblib files, and generated report artifacts on the same backup schedule or enable S3 bucket versioning + cross-region replication.

### Restore Verification Procedure

```bash
# Restore database into a clean target database and verify schema head
pg_restore --clean --if-exists -h "$PGHOST" -U "$PGUSER" -d "$PGDATABASE" lumina_pg_backup.dump
alembic current
```

> **Note on Recovery Targets (RPO / RTO):** Actual RPO/RTO depends on your deployment topology (snapshot frequency, WAL archiving interval, and object storage replication). Validate RPO/RTO by executing scheduled restore drills in staging before publishing external SLAs.

---

## 7. Incident Response Runbooks

### A. Suspected Credential Compromise / Secret Leak
1. Rotate `SESSION_SECRET_KEY`, `CSRF_SECRET_KEY`, API keys (`GEMINI_API_KEY`, `GROQ_API_KEY`, `STRIPE_SECRET_KEY`, `RESEND_API_KEY`), and database passwords immediately.
2. Revoke active sessions in `sessions` (`UPDATE sessions SET is_revoked = true WHERE is_revoked = false;`) so all clients must re-authenticate.
3. Inspect `audit_events` for suspicious actor IPs and workspace changes.

### B. Repeated Login Brute-Force Spike (`429 Too Many Requests`)
1. Check structured logs for `security:login_lockout` audit entries and correlation `request_id` values.
2. Confirm upstream proxy forwards accurate client IPs (`X-Forwarded-For` / `X-Real-IP`).
3. Verify affected users received `security_event` notifications.

### C. Readiness Probe Failing (`/health/ready` returning `503`)
1. Inspect `checks.database` and `checks.storage` fields in the JSON response.
2. Check PostgreSQL availability, connection pool exhaustion (`DB_POOL_SIZE` / `DB_MAX_OVERFLOW`), and disk space/permissions on `STORAGE_LOCAL_ROOT`.

---

## 8. Post-Deployment Smoke Test Checklist

- [ ] `GET /health/live` returns `200 {"status": "alive", ...}`
- [ ] `GET /health/ready` returns `200 {"status": "ready", "checks": {"database": "connected", "storage": "writable"}}`
- [ ] Security headers present (`X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, `Referrer-Policy`)
- [ ] `X-Request-ID` returned on responses and preserved when supplied by proxy
- [ ] Unauthenticated protected endpoints return `401` with structured JSON envelope (`code`, `message`, `detail`, `request_id`) and zero stack traces
- [ ] Cookie-authenticated `POST` without `X-CSRF-Token` returns `403`
- [ ] Register -> Upload Dataset -> Profile -> Notification badge updates in dashboard header -> Mark all read succeeds
- [ ] Sign Out revokes session and redirects to `/sign-in`

