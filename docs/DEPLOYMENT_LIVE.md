# Live Deployment Procedure (Limited Public Beta)

**Honest status in THIS sandbox:** No public domain/DNS, no cloud provider credentials, no public
network, no HTTPS-capable live endpoint. **No live public URL is claimed.** Everything below is
implemented + locally verified (Docker + isolated PostgreSQL); the **manual requirements** at the end
must be done by an operator on a real host. 

## Cheapest reliable topology (single VPS, no Kubernetes)

One small VPS (≥2 vCPU / 4 GB RAM / 40 GB SSD; measured app ~hundreds MB; 1M-row profile ~20s).
`docker compose` single-worker. **No Kubernetes.** Optional managed PostgreSQL instead of local
`db`. **`Caddy`** automatic HTTPS. Persistent volumes. 

```
Internet → Caddy(:80/:443, TLS) → frontend:80 (nginx SPA + /api proxy) → backend:8000 (gunicorn,1 worker)
                                                  backend → db (PostgreSQL, not public)
```

## Exact commands

```bash
# 1. provision VPS, install Docker + compose; open ports 22,80,443; close 8000/5173/5432
# 2. point DNS A/AAAA for $CADDY_DOMAIN at the VPS IP; wait propagation; verify `dig`
# 3. clone repo
git clone <repo> nexus-data && cd nexus-data

# 4. create .env from template; DO NOT commit; set ALL secrets (see SECRETS)
cp .env.production.example .env
python3 -c "import secrets;print('SECRET_KEY='+secrets.token_urlsafe(48))"      # append
python3 -c "import secrets;print('JWT_SECRET='+secrets.token_urlsafe(48))"      # append (different)
python3 -c "import secrets;print('CSRF_SECRET='+secrets.token_urlsafe(48))"     # append (different)
python3 -c "import secrets;print('POSTGRES_PASSWORD='+secrets.token_urlsafe(24))" # append
# or: bash backend/scripts/rotate_secrets.sh
# set: ENV=production DEBUG=false COOKIE_SECURE=true CORS_ORIGINS=https://$CADDY_DOMAIN
#      CADDY_DOMAIN=your.domain WORKER_INLINE=false DATABASE_URL=... CONTACT_EMAIL=...
#      NOTEBOOK_EXECUTION_ENABLED=false REGISTRATION_OPEN=... BETA_ALLOWED_EMAILS=... MAX_USERS=...

# 5. production database: managed PostgreSQL OR compose `db`; NEVER expose 5432
#    set DATABASE_URL=postgresql://nexus:<PGPASS>@db:5432/nexus_data  (managed: host, sslmode=require)

# 6. backup BEFORE migration (existing data):
pg_dump --format=custom --no-owner --no-acl "$DATABASE_URL" > pre-migration-backup.dump
tar -C "$STORAGE_PATH" -czf storage-backup.tar.gz .

# 7. build production images
docker compose -f docker-compose.prod.yml build

# 8. STAGING migration first on a copy DB (never on prod first); then:
docker compose -f docker-compose.prod.yml run --rm backend python -m alembic upgrade head
#    (prod image also runs `alembic upgrade head` before gunicorn on start; failures exit non-zero -> not started)

# 9. start (single backend worker; one standalone job worker; WORKER_INLINE=false)
docker compose -f docker-compose.prod.yml up -d

# 10. verify health (no secrets printed)
curl -fsS https://$CADDY_DOMAIN/health && echo
curl -fsS https://$CADDY_DOMAIN/ready  && echo
curl -fsS https://$CADDY_DOMAIN/metrics | head
docker compose -f docker-compose.prod.yml ps
docker compose -f docker-compose.prod.yml logs --tail=50
```

**`docker-compose.prod.yml`** uses `gunicorn --workers 1`, `WORKER_INLINE=false`, `ENV=production`,
`DEBUG=false`, `COOKIE_SECURE=true`, `CORS_ORIGINS=${CORS_ORIGINS}`, `SECRET_KEY`/`JWT_SECRET`/
`CSRF_SECRET=${...}` required, `${POSTGRES_PASSWORD}` required, `127.0.0.1` backend/frontend,
`db` no ports, `restart: unless-stopped`, healthchecks, `memory` limits on worker, persistent
`postgres_data`/`backend_*`/`caddy_*`. `.dockerignore`. `Caddyfile`. `frontend nginx
client_max_body_size 200m`. 

## Manual requirements NOT completable in this sandbox (operator)

- Public **domain + DNS** (`A`/`AAAA`→VPS IP); **open 80/443; close 8000/5173/5432**; real **TLS
  cert** (Caddy auto Let's Encrypt; verify `curl -fsS https://$DOMAIN/health`, `openssl s_client`,
  cert renewal). **Cannot verify live HTTPS without a public domain.** Local `tls internal` only for testing.
- `CONTACT_EMAIL`, beta channel, real `CADDY_DOMAIN`. **No fabricated contact.**
- **Secret rotation** for any previously-exposed historical secrets (see `SECURITY.md`, `docs/SECRETS_ROTATION.md`).
- Production PostgreSQL at scale; real backup scheduling (cron) executing `docs/BACKUP_RESTORE.md`;
  monitoring sinks (`/metrics`, JSON logs, `docker stats`, logrotate); disk/storage alerts.
- **Gitleaks + Trivy in CI** on a real runner; `npm audit`/`pip-audit`. 

## Rollback

`docker compose -f docker-compose.prod.yml ...` redeploy previous image tag; DB `alembic downgrade -1`
(**only with tested backup; irreversible migrations require backup first**); restore from
`docs/BACKUP_RESTORE_VERIFIED.md`. **No `docker compose down -v`** (would delete volumes!). 
