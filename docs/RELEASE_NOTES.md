# Release Notes — Limited Public Beta

## Status

**READY FOR LIMITED PUBLIC BETA — DEPLOYMENT PENDING MANUAL REQUIREMENTS.** (Not full public
release; not claiming live.) Prior code-level verdict READY FOR LIMITED PUBLIC BETA; this phase added
deployment hardening + verified infrastructure locally; **public live URL not created.**

## Verified here

309 backend tests green; frontend `tsc`+`vite`; `alembic upgrade head` clean **SQLite + real
PostgreSQL 18.6** (fixed `001_initial` PG ordering); `pip-audit` clean; `gitleaks` no leaks;
`npm audit` reduced; `trivy` image scan run; production `docker build`+`docker run`+`alembic`+
`gunicorn --workers 1`+`/health`+`/ready`; **backup/restore on real PostgreSQL**; production
**fail-closed**; secrets rotated (local, untracked); `.dockerignore`; `Caddyfile`; `docker-compose`
config. 

## New in this phase

`.dockerignore`, `Caddyfile`, `docker-compose.prod` caddy + pinned + `client_max_body_size`,
`Dockerfile.prod` apt-upgrade + `wheel/setuptools` upgrade, beta registration controls
(`REGISTRATION_OPEN`/`BETA_ALLOWED_EMAILS`/`MAX_USERS`/`BETA_INVITE_CODE`/`CONTACT_EMAIL`),
`GET /metrics`, `docs/{DEPLOYMENT_LIVE,SECRETS_ROTATION,MONITORING,LAUNCH_CHECKLIST,RELEASE_NOTES}.md`,
`Landing /welcome`, `CHANGELOG`. 

## Manual operator requirements

Public **domain+DNS+TLS** (Caddy); **rotate historical secrets**; production PostgreSQL; backup cron;
monitoring sinks; `CONTACT_EMAIL`; real CI; HTTPS verification. See `docs/DEPLOYMENT_LIVE.md`,
`docs/SECRETS_ROTATION.md`, `docs/LAUNCH_CHECKLIST.md`, `docs/BETA.md`. 

## Known limitations

See `docs/REMAINING_WORK.md`. Single-worker; in-memory; no reset/account-delete; notebook disabled;
spreadsheet subset; no cert. No SLA. 
