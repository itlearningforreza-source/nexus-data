#!/usr/bin/env bash
# Generate fresh secrets for SECRET_KEY, JWT_SECRET, CSRF_SECRET.
# Prints new values; you must update your secret store / .env and restart.
# Does NOT modify any file. Rotating secrets invalidates existing sessions.
set -euo pipefail
python3 - <<'PY'
import secrets
for name in ("SECRET_KEY", "JWT_SECRET", "CSRF_SECRET"):
    print(f"{name}={secrets.token_urlsafe(48)}")
PY
