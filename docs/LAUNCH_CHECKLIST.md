# Beta Launch Checklist

Evidence-based; `[x]` = verified in this sandbox / repo; `[ ]` = operator manual (see `docs/DEPLOYMENT_LIVE.md`).

## Security
- [x] Secrets not hardcoded; not committed; `.gitignore`+`.dockerignore`; `gitleaks` no leaks; production fail-closed; `scripts/rotate_secrets.sh`. 
- [ ] **Rotate any historical exposed secrets** (`docs/SECRETS_ROTATION.md`); revoke at provider; scrub history on private clone (no force-push here). 
- [x] `pip-audit` no known vulns; `npm audit` reduced (1 moderate+1 high build-tool; documented); `trivy` scan run (base-image findings documented; app deps clean); lockfiles; pinned base. 
- [ ] `gitleaks`+`trivy` on real CI runner; container image scan. 
- [x] Secure cookies `COOKIE_SECURE=true` prod; CSRF; HttpOnly. 
- [ ] **HTTPS verified** (no public domain in sandbox). 
- [ ] Firewall verified; DB not public; backend localhost. 
- [x] Tenant isolation tested. 

## Infrastructure
- [ ] **Production deployment** (no cloud here; `docs/DEPLOYMENT_LIVE.md`; compose `config` verified; **local** `docker run` verified; `caddy` variant written, **not** run against public DNS). 
- [ ] **Domain + DNS + TLS.** 
- [x] Persistent DB + files (`postgres_data`,`backend_*`,`caddy_*`). 
- [x] Health + readiness. 
- [x] Logs (JSON; rotation doc). 
- [x] Monitoring (`/metrics`,`docs/MONITORING.md`). 
- [x] **Backup schedule procedure** + **restore test** (`docs/BACKUP_RESTORE_VERIFIED.md`); not auto-scheduled. 
- [ ] RPO/RTO operator-set. 
- [x] Rollback documented; `alembic downgrade -1` + backup; **no `down -v`.** 
- [x] Resource limits; single worker; `client_max_body_size 200m`. 

## Application
- [x] Registration (controls) / Login / Logout / me / change-password; auth. 
- [x] Upload + validation + decompression bomb. 
- [x] Profile. 
- [x] Prepare (clean+transform). 
- [x] Analyze (stats+ML+spreadsheet). 
- [x] Visualize. 
- [x] Export (+injection). 
- [x] Job processing (QUEUED→RUNNING→COMPLETED;FAILED;CANCELLED;TIMED_OUT). 
- [x] Error handling + safe errors. 
- [x] Restart persistence (DB+storage; recover abandoned jobs; in-memory caveats). 

## Product
- [x] Accurate feature descriptions; honest `docs/`; `Landing /welcome`; **no fabricated testimonials/users/benchmarks/logos/certs**; limitations disclosed; `PRIVACY/TERMS/COOKIES/DATA_RETENTION`; contact = operator; feedback = repo/contact; `docs/BETA.md`. 
- [x] Notebook disabled; no fake. 
