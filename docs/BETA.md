# Limited Public Beta Policy

**Readiness: READY FOR LIMITED PUBLIC BETA** (not full public release). Honest scope.

## Beta target users

Controlled, small group of **trusted users**; **not** an open anonymous multi-tenant SaaS in this
release. Students / researchers / analysts evaluating core data workflows on **their own data**.

## Maximum users / capacity

**No hard quota enforced in-app** (no billing). Recommend small closed cohort; capacity bounded by
single-worker topology + hardware (see `docs/DEPLOYMENT_TOPOLOGY.md`, `docs/PERFORMANCE`-style
measurements in `RELEASE_READINESS.md`; 1M-row profile ~20s on local hw; 10M not tested). 
**Not claimed scalable.**

## Supported topology

Single backend worker + optional one standalone job worker; single-worker. `gunicorn --workers 1`.
See `docs/DEPLOYMENT_TOPOLOGY.md`.

## Supported features (core, verified)

IMPORT→PROFILE→PREPARE→ANALYZE→VISUALIZE→EXPORT→REPRODUCE; auth (register/login/logout/change-password);
projects; datasets + versions + restore; cleaning; transformation pipeline; read-only SQL (DuckDB);
charts; descriptive stats; t-tests; ANOVA; chi-square; non-parametric; correlation; OLS; time-series;
**spreadsheet formula engine**; **scikit-learn ML**; reports (HTML/PDF); exports; saved queries;
**single-process jobs**; **AI Analyst** (optional, computed facts + optional LLM); **notes**.

## Unsupported / disabled / not implemented (honest)

- **Notebook code execution: DISABLED by default** (`NOTEBOOK_EXECUTION_ENABLED=false`). Restricted
  subprocess is **not** a hard sandbox. Enable only for trusted single-tenant self-host. UI hides Run;
  API returns `notebook_disabled`.
- **Econometrics & quantitative finance:** implemented as backend services + tests, **not exposed via
  public HTTP**, not part of guaranteed core. (Spreadsheet `XLOOKUP/SUMIFS/...` not implemented; see
  `docs/SPREADSHEET_LIMITS.md`.) `sector_constraints` not supported. 
- **Password reset:** NOT implemented (no email infra). **Account deletion:** NOT implemented (manual).
  **Refresh tokens:** NOT. **Email verification:** model field only, not enforced. **RBAC/sharing:** NOT.
  **Payments/billing:** NOT. **Public self-serve registration hardening:** registration open; restrict in beta.
- No SLA, no guaranteed uptime, no backup-as-a-service, no enterprise/SOC/GDPR certification.

## Privacy / data handling

Local-first; no telemetry; no third-party tracking; no payment data. Optional third-party LLM receives
**computed facts only**. See `docs/PRIVACY.md`, `docs/DATA_RETENTION.md`, `docs/TERMS.md`, `docs/COOKIES.md`.

## Contact / feedback

Operator-provided contact channel (see deployment `CONTACT_EMAIL` + repo). **No fabricated contact.**
Use repo issues for feedback. **Incident reporting:** see `SECURITY.md` + contact.

## Beta service expectations

Best-effort; no SLA; sessions may invalidate on restart (in-memory revocation; single worker);
backups operator-managed; breaking changes possible; known limitations disclosed. 

## Known limitations

See `docs/REMAINING_WORK.md`. 

## Backup policy

Operator-managed; `docs/BACKUP_RESTORE.md` + **`docs/BACKUP_RESTORE_VERIFIED.md`** (real PostgreSQL
restore test). 

## Recovery policy

Restore DB + storage; `alembic upgrade head`; `recover_abandoned_jobs`; `docs/BACKUP_RESTORE*.md`. 
