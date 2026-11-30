# Secret Rotation & Git Security (no secret values disclosed)

## Findings (verified; values NOT printed)

- **Tracked in repo:** only `.env.example`, `.env.production.example` with `CHANGE_ME...` placeholders.
  **`.env`, `.env.production`, `*.key`, `*.pem`, `nexus.db` are NOT tracked** (`.gitignore` +
  `git ls-files` + `git check-ignore`). 
- **Git history (`nexus-data`, commit `97f961d`, etc.):** contained **placeholder/test-only** values:
  `SECRET_KEY=supersecretkey`, `JWT_SECRET=superjwtsecret`, `nexus_password`, and compose
  `CORS_ORIGINS=*`. **These are not real provider credentials**, but any deployment must NOT use them.
  `nexus-data` history also has generated `.env`? No—`.env` was never committed. 
- **`gitleaks detect --source .`** on this tree: **no leaks found** (9 commits, ~100MB scanned).
- **Parent `alat olah data`** has **untracked** `generate_nexus_data.py` (a *different* repo) that
  would **recreate hardcoded `supersecretkey`/`nexus_password`**; not part of nexus-data; **do not run
  on a hardened tree.** 
- **No real provider API keys** (`AI_API_KEY`, etc.) present; `AI_*` unset/empty in template.

## Types & rotation

| Type | Where | Rotate by |
|---|---|---|
| `SECRET_KEY` | env `.env`/`docker-compose` | `secrets.token_urlsafe(48)`; restart. (Not used to sign JWT currently; reserved.) |
| `JWT_SECRET` | env | regenerate; **invalidates all sessions**; restart. Revoke tokens (logout). |
| `CSRF_SECRET` | env | regenerate; restart; cookie re-issued on next login. |
| `POSTGRES_PASSWORD` | env + `pg` | `ALTER USER nexus PASSWORD '<new>';` update `DATABASE_URL`; restart; (not public). |
| `AI_API_KEY` | env | revoke + regenerate at LLM provider; update `.env`; restart. **Never commit.** |
| `REDIS_URL` password | env | provider regenerate; update; restart. |
| App LLM/SMTP/other provider keys | env | revoke + regenerate at provider. |

`backend/scripts/rotate_secrets.sh` prints fresh `SECRET_KEY/JWT_SECRET/CSRF_SECRET`. 

## Actions performed here (honest)

- **Rotated the current LOCAL, untracked `.env` secrets** (`SECRET_KEY`,`JWT_SECRET`,`CSRF_SECRET`,
  `POSTGRES_PASSWORD`, `nexus_password`→random). **Not printed.** 
- Verified `.env` ignored; `.dockerignore`; no committed `.env`. 
- **NOT** rewritten git history (non-destructive; **no force-push**). 

## If a real secret was ever committed (operator, on a private clone)

1. **Revoke at provider first** (the scan cannot prove a committed value is still valid). 
2. Scrub history **on a clean clone**: `git filter-repo --replace-text <replacements>` or
   `git filter-branch`. **`gitleaks` re-scan.** 3. `git push --force` ONLY by an authorized operator
   on a backup; **this remediation does not force-push.** 4. `git gc --prune`. 5. rotate replacements.
   **Not executed here.** 

## Production validation

`ENV=production` + `DEBUG=false` requires `SECRET_KEY`,`JWT_SECRET`,`CSRF_SECRET` **≥32**,
`CORS_ORIGINS` no `*`, `COOKIE_SECURE=true`, `COOKIE_SAMESITE`, `WORKER_INLINE=false`, positive TTL;
**fails closed** (`RuntimeError`). Verified. 

## Secret scanning in CI

`.github/workflows/ci.yml` runs `gitleaks`. **`gitleaks` executed here successfully.** 
