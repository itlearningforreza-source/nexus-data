# Contributing

## Development workflow

1. **Fork & branch:** `git checkout -b <branch>` (conventional branch names: `fix/...`, `feat/...`, `docs/...`).
2. **Coding:** follow existing patterns in the module you're changing. Keep changes scoped — no unnecessary abstraction, no duplicated logic.
3. **Testing:** add/extend tests under `backend/tests/`; run the full suite (`cd backend && python -m pytest tests/ -q`) — all must pass before merge.
4. **Frontend:** `npm run build` must pass (type-check + build).
5. **Docs:** update affected docs (API, Database, Data Engine, Statistical Methods, Remaining Work, Changelog).
6. **PR:** clear title + description; link to the issue; include test evidence (commands run + results).

## Code style

- Python: PEP 8 (100-char lines), type annotations, `from __future__ import annotations`.
- Frontend: TypeScript strict, Tailwind, existing component patterns.
- Commits: imperative mood ("Add...", "Fix..."), reference issues when applicable.

## Architecture decisions

Decisions go in `docs/ADR/` (e.g., `docs/ADR/001-jobs-lifecycle.md`). ADRs record context, options, and consequences — not every refactor.

## Areas & owners

See [ROADMAP.md](ROADMAP.md) and [docs/REMAINING_WORK.md](docs/REMAINING_WORK.md) for ownership. Areas: security, backend, database, data engine, statistics, econometrics, ML, AI, frontend, devops, docs.

## Reporting bugs

Use the bug report template (if added) or include:
1. Environment (OS, Python/Node versions, Docker).
2. Steps to reproduce.
3. Expected vs actual behavior (with logs if relevant).

## Questions

Open a GitHub issue with the `question` label or discuss in the repo discussions.
