# AI Data Analyst

`app/services/ai.py` — tool-backed assistant that plans and executes analyses with the real engine.

> Status: implemented but coverage limited (see [docs/REMAINING_WORK.md](REMAINING_WORK.md)).

## Workflow (contract)

1. **Understand:** parse user intent; inspect dataset schema (via tools).
2. **Plan:** identify relevant columns; select tools; state plan to user.
3. **Execute:** run real computations (stats/SQL/cleaning); **never invent** values.
4. **Validate:** re-run with independent methods where possible; flag anomalies.
5. **Explain:** cite dataset/columns/computations; state limitations + uncertainty.

## Tools (execute-only)

- `sql_run` — read-only SQL via the validated engine.
- `stats` — descriptive/correlation/regression via `stats.py`.
- `cleaning` — apply documented cleaning ops.
- `profile` — schema/quality profile.

## Controls

- Tool permission allowlist (server-side).
- Query validation (SQL allowlist).
- Execution limits (timeouts, row caps).
- Cost monitoring (planned; see Remaining Work).
- Sensitive data redaction (planned; see Remaining Work).
- Provider abstraction via env (`AI_BASE_URL`, `AI_MODEL`, `AI_API_KEY`) — external providers supported; local models optional.
- Graceful fallback: AI-disabled mode (stats-only UI) when no provider configured.

## Hard lines

- Never fabricate statistics, coefficients, p-values, chart observations, or data sources.
- All numerical claims originate from real computation.

## Limitations

- Single-turn plan/execute loop (no multi-step agent loops beyond tool calls).
- Context window: analysis summaries capped.
