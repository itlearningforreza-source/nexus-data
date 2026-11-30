from __future__ import annotations

import os
import time
import uuid
from collections import defaultdict, deque
from typing import Callable

from fastapi import FastAPI, Request, Response, Depends
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.database import init_db, get_db
from app.core.errors import AppError
from app.core.logging import configure_logging, new_request_id
from app.core.security import verify_csrf_token
from app.api.endpoints import (
    auth, users, projects, datasets, sql, charts, dashboards, analysis, notebooks,
    ai, reports, misc, spreadsheet,
)

configure_logging()
import logging

logger = logging.getLogger("nexus")

app = FastAPI(
    title="Nexus Data API",
    version="1.0.0",
    description="All-in-one data analytics platform: import, profile, clean, transform, SQL, visualize, model and report.",
    openapi_url="/api/v1/openapi.json",
    docs_url="/api/v1/docs",
    redoc_url="/api/v1/redoc",
)

# ── Rate limiting ───────────────────────────────────────────────────────────
# Sliding-window limiter. Redis is used when configured and reachable;
# otherwise an in-process sliding window (per worker) applies.
from collections import defaultdict
import threading

_rate_limit_storage: dict[str, deque[float]] = defaultdict(deque)
_request_count = 0
_rate_limit_lock = threading.Lock()

_redis_client = None
if settings.ENV == "production":
    try:
        import redis

        redis_url = os.getenv("REDIS_URL")
        if redis_url:
            _redis_client = redis.from_url(redis_url, decode_responses=True)
            logger.info("Redis rate limiting enabled")
    except Exception as e:
        logger.warning(f"Redis not available for rate limiting: {e}")


def _rate_limit_key(request: Request) -> str:
    """Generate rate limit key from client IP."""
    client_ip = request.client.host if request.client else "unknown"
    user_id = getattr(request.state, "user_id", None)
    return f"{client_ip}:{user_id or 'anon'}"


async def _check_rate_limit_redis(key: str, window: int, max_requests: int) -> tuple[bool, int]:
    """Check rate limit using Redis sorted set."""
    if not _redis_client:
        return True, max_requests
    now = time.time()
    pipeline = _redis_client.pipeline()
    pipeline.zremrangebyscore(key, 0, now - window)
    pipeline.zcard(key)
    pipeline.zadd(key, {str(now): now})
    pipeline.expire(key, window + 1)
    results = pipeline.execute()
    current = results[1]
    remaining = max(0, max_requests - current)
    return current < max_requests, remaining


async def _check_rate_limit_memory(key: str, window: int, max_requests: int) -> tuple[bool, int]:
    """Check rate limit using in-memory sliding window."""
    now = time.time()
    with _rate_limit_lock:
        bucket = _rate_limit_storage[key]
        while bucket and bucket[0] < now - window:
            bucket.popleft()
        allowed = len(bucket) < max_requests
        if allowed:
            bucket.append(now)
        return allowed, max(0, max_requests - len(bucket))


# Endpoints exempt from rate limiting (public/health/docs/root)
_RATE_LIMIT_EXEMPT_PATHS = {
    "/health", "/ready", "/live", "/",
    "/api/v1/docs", "/api/v1/openapi.json", "/api/v1/redoc",
    "/api/v1/health", "/api/v1/ready", "/api/v1/live",
}


async def rate_limit_middleware(request: Request, call_next: Callable) -> Response:
    """Rate limiting middleware using sliding window."""
    if not settings.RATE_LIMIT_ENABLED:
        return await call_next(request)

    if request.url.path in _RATE_LIMIT_EXEMPT_PATHS:
        return await call_next(request)

    key = _rate_limit_key(request)
    window = settings.RATE_LIMIT_WINDOW_SECONDS
    max_requests = settings.RATE_LIMIT_MAX

    if _redis_client:
        allowed, remaining = await _check_rate_limit_redis(key, window, max_requests)
    else:
        allowed, remaining = await _check_rate_limit_memory(key, window, max_requests)

    if not allowed:
        return JSONResponse(
            status_code=429,
            content={
                "message": "Rate limit exceeded. Please slow down.",
                "error": "rate_limited",
                "retry_after": int(window),
            },
            headers={
                "Retry-After": str(int(window)),
                "X-RateLimit-Limit": str(max_requests),
                "X-RateLimit-Remaining": "0",
                "X-RateLimit-Reset": str(int(time.time() + window)),
            },
        )

    response = await call_next(request)

    response.headers["X-RateLimit-Limit"] = str(max_requests)
    response.headers["X-RateLimit-Remaining"] = str(remaining)
    response.headers["X-RateLimit-Reset"] = str(int(time.time() + window))

    return response

# CSP middleware
async def csp_middleware(request: Request, call_next: Callable) -> Response:
    """Add Content Security Policy headers."""
    response = await call_next(request)
    
    if settings.CSP_ENABLED:
        # Strict CSP - adjust as needed for frontend resources
        csp = (
            "default-src 'self'; "
            "script-src 'self' 'unsafe-inline' 'unsafe-eval'; "
            "style-src 'self' 'unsafe-inline' https://fonts.googleapis.com; "
            "font-src 'self' https://fonts.gstatic.com; "
            "img-src 'self' data: blob:; "
            "connect-src 'self' https://*.supabase.co wss://*.supabase.co; "
            "frame-ancestors 'none'; "
            "base-uri 'self'; "
            "form-action 'self';"
        )
        response.headers["Content-Security-Policy"] = csp
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
        response.headers["Permissions-Policy"] = "geolocation=(), microphone=(), camera=()"
    
    return response

app.middleware("http")(rate_limit_middleware)
app.middleware("http")(csp_middleware)

# CORS configuration
_cors_origins = [o.strip() for o in settings.CORS_ORIGINS.split(",") if o.strip()]
if settings.ENV == "production":
    if "*" in _cors_origins or not _cors_origins:
        logger.warning("CORS_ORIGINS was '*' or empty in production; restricting to localhost")
        origins = ["http://localhost:5173", "http://127.0.0.1:5173"]
    else:
        origins = [o for o in _cors_origins if o.startswith(("http://", "https://"))]
        if not origins:
            logger.warning("No valid origins in CORS_ORIGINS; restricting to localhost")
            origins = ["http://localhost:5173", "http://127.0.0.1:5173"]
else:
    origins = [o for o in _cors_origins if o] or ["http://localhost:5173", "http://127.0.0.1:5173"]

app.add_middleware(
    CORSMiddleware,
    allow_origins=origins,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=["*"],
    expose_headers=["X-RateLimit-Limit", "X-RateLimit-Remaining", "X-RateLimit-Reset", "X-Request-ID", "X-Duration-Ms"],
)


# ── CSRF double-submit protection ───────────────────────────────────────────
# For authenticated browser sessions, require a signed CSRF token in the
# X-CSRF-Token header that matches the nexus_csrf cookie. Programmatic
# clients without the auth cookie are exempt (bearer-token mode).
_CSRF_EXEMPT_PATHS = {
    "/api/v1/auth/login", "/api/v1/auth/register",
    "/health", "/ready", "/live", "/",
}


async def csrf_middleware(request: Request, call_next: Callable) -> Response:
    if not settings.CSRF_ENABLED:
        return await call_next(request)
    if request.method not in ("POST", "PUT", "PATCH", "DELETE"):
        return await call_next(request)
    if request.url.path in _CSRF_EXEMPT_PATHS:
        return await call_next(request)
    if not request.cookies.get(settings.COOKIE_NAME):
        return await call_next(request)  # bearer-token clients
    if not verify_csrf_token(request.headers.get("X-CSRF-Token")):
        return JSONResponse(
            status_code=403,
            content={"message": "CSRF token missing or invalid.", "error": "csrf_required"},
        )
    return await call_next(request)


app.middleware("http")(csrf_middleware)


@app.middleware("http")
async def request_context(request: Request, call_next):
    global _request_count
    _request_count += 1
    request_id = new_request_id()
    start = time.perf_counter()
    request.state.request_id = request_id
    try:
        response = await call_next(request)
    except AppError as exc:
        return JSONResponse(status_code=exc.status_code, content={
            "message": exc.message, "error_id": request_id, "code": exc.code,
            "detail": exc.detail,
        })
    except Exception as exc:  # noqa: BLE001
        logger.exception("unhandled error on %s %s", request.method, request.url.path)
        return JSONResponse(status_code=500, content={
            "message": "An unexpected error occurred. Please try again or contact support.",
            "error_id": request_id,
        })
    duration_ms = (time.perf_counter() - start) * 1000
    response.headers["X-Request-ID"] = request_id
    response.headers["X-Duration-Ms"] = f"{duration_ms:.1f}"
    logger.info(
        "request",
        extra={"request_id": request_id, "operation": f"{request.method} {request.url.path}",
               "duration_ms": round(duration_ms, 1), "status": response.status_code},
    )
    return response


@app.on_event("startup")
def on_startup():
    from app.core import jobs  # noqa: F401  (registers the Job model)
    init_db()
    if not settings.WORKER_INLINE:
        # A separate worker owns the queue; recover jobs abandoned by dead workers.
        db = jobs.SessionLocal()
        try:
            jobs.recover_abandoned_jobs(db)
        finally:
            db.close()
    logger.info("Nexus Data started")


@app.on_event("shutdown")
def on_shutdown():
    logger.info("Nexus Data shutting down")
    # Close Redis connection if open
    global _redis_client
    if _redis_client:
        _redis_client.close()


# Health check endpoints
@app.get("/health", tags=["health"])
def health_check():
    """Liveness probe - basic service availability."""
    return {
        "status": "ok",
        "service": "nexus-data",
        "version": "1.0.0",
        "timestamp": time.time(),
    }


@app.get("/ready", tags=["health"])
def readiness_check(db: Session = Depends(get_db)):
    """Readiness probe - service ready to handle requests (DB connected)."""
    try:
        # Check database connectivity
        db.execute(text("SELECT 1"))
        db_status = "ok"
    except Exception as e:
        logger.error("Readiness check failed: %s", e)
        db_status = "error"
    
    # Check storage directories
    storage_ok = settings.storage_dir.exists() and settings.storage_dir.is_dir()
    cache_ok = settings.cache_dir.exists() and settings.cache_dir.is_dir()
    
    ready = db_status == "ok" and storage_ok and cache_ok
    
    return JSONResponse(
        status_code=200 if ready else 503,
        content={
            "status": "ready" if ready else "not ready",
            "checks": {
                "database": db_status,
                "storage": "ok" if storage_ok else "error",
                "cache": "ok" if cache_ok else "error",
            },
            "timestamp": time.time(),
        },
    )


@app.get("/live", tags=["health"])
def liveness_check():
    """Liveness probe - process is alive."""
    return {
        "status": "alive",
        "timestamp": time.time(),
    }


# API v1 routes
app.include_router(auth.router, prefix="/api/v1")
app.include_router(users.router, prefix="/api/v1")
app.include_router(projects.router, prefix="/api/v1")
app.include_router(datasets.router, prefix="/api/v1")
app.include_router(sql.router, prefix="/api/v1")
app.include_router(charts.router, prefix="/api/v1")
app.include_router(dashboards.router, prefix="/api/v1")
app.include_router(analysis.router, prefix="/api/v1")
app.include_router(analysis.ML_ROUTER, prefix="/api/v1")
app.include_router(notebooks.router, prefix="/api/v1")
app.include_router(ai.router, prefix="/api/v1")
app.include_router(reports.router, prefix="/api/v1")
app.include_router(misc.router, prefix="/api/v1")
app.include_router(spreadsheet.router, prefix="/api/v1")


@app.get("/metrics", tags=["health"], include_in_schema=False)
def metrics(db: Session = Depends(get_db)):
    """Minimal Prometheus-style metrics. No secrets/data exposed."""
    try:
        db.execute(text("SELECT 1"))
        db_ok = 1
    except Exception:
        db_ok = 0
    from app.models import Job
    try:
        queued = db.query(Job).filter(Job.status == "QUEUED").count()
        running = db.query(Job).filter(Job.status == "RUNNING").count()
        failed = db.query(Job).filter(Job.status == "FAILED").count()
        timed_out = db.query(Job).filter(Job.status == "TIMED_OUT").count()
    except Exception:
        queued = running = failed = timed_out = 0
    lines = [
        "# HELP nexus_up Application up", "# TYPE nexus_up gauge", f"nexus_up 1",
        "# TYPE nexus_db_up gauge", f"nexus_db_up {db_ok}",
        "# TYPE nexus_jobs_queued gauge", f"nexus_jobs_queued {queued}",
        "# TYPE nexus_jobs_running gauge", f"nexus_jobs_running {running}",
        "# TYPE nexus_jobs_failed gauge", f"nexus_jobs_failed {failed}",
        "# TYPE nexus_jobs_timed_out gauge", f"nexus_jobs_timed_out {timed_out}",
        "# TYPE nexus_requests_total counter", f"nexus_requests_total {_request_count}",
    ]
    from fastapi.responses import PlainTextResponse
    return PlainTextResponse("\n".join(lines) + "\n", media_type="text/plain; version=0.0.4")


@app.get("/")
def root():
    return {
        "app": "Nexus Data",
        "version": "1.0.0",
        "docs": "/api/v1/docs",
        "health": "/health",
        "ready": "/ready",
        "live": "/live",
    }
