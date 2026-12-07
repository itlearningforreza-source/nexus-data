from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path

from fastapi import APIRouter, Depends
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.core.config import settings
from app.core.database import get_db
from app.core.errors import NotFoundError
from app.models import (
    Chart, Dashboard, Dataset, Notebook, Project, Query, Report,
)
from app.repositories.dataset_repo import dataset_dict
from app.schemas import ExportRequest
from app.services import export as export_service

from app.repositories.dataset_repo import get_dataset_for_user, load_dataset_df

router = APIRouter(tags=["search-jobs-export"])


# ── Global Search ─────────────────────────────────────────────────────────
@router.get("/search")
def global_search(q: str = "", user=Depends(get_current_user), db: Session = Depends(get_db)):
    """Search across resources owned by the current user only (tenant isolation)."""
    query = (q or "").strip().lower()
    results = {"projects": [], "datasets": [], "charts": [], "dashboards": [], "reports": [],
               "queries": [], "notebooks": [], "columns": []}
    if not query:
        return results
    def _lk(term):
        return f"%{term}%"
    # owned projects
    owned = db.query(Project).filter(Project.owner_id == user.id).all()
    owned_ids = [p.id for p in owned]
    for p in owned:
        if query in p.name.lower():
            results["projects"].append({"id": p.id, "name": p.name, "description": p.description, "type": "project"})
    if not owned_ids:
        return results
    like = _lk(query)
    for d in db.query(Dataset).filter(Dataset.project_id.in_(owned_ids), Dataset.name.ilike(like)).limit(10):
        results["datasets"].append(dataset_dict(d) | {"type": "dataset"})
    for c in db.query(Chart).filter(Chart.project_id.in_(owned_ids), Chart.name.ilike(like)).limit(10):
        results["charts"].append({"id": c.id, "name": c.name, "type": "chart", "chart_type": c.chart_type, "dataset_id": c.dataset_id})
    for d in db.query(Dashboard).filter(Dashboard.project_id.in_(owned_ids), Dashboard.name.ilike(like)).limit(10):
        results["dashboards"].append({"id": d.id, "name": d.name, "type": "dashboard"})
    for r in db.query(Report).filter(Report.project_id.in_(owned_ids), Report.name.ilike(like)).limit(10):
        results["reports"].append({"id": r.id, "name": r.name, "type": "report"})
    for n in db.query(Notebook).filter(Notebook.project_id.in_(owned_ids), Notebook.name.ilike(like)).limit(10):
        results["notebooks"].append({"id": n.id, "name": n.name, "type": "notebook"})
    for q2 in db.query(Query).filter(Query.user_id == user.id, Query.sql.ilike(like), Query.is_saved == True).limit(10):
        results["queries"].append({"id": q2.id, "name": q2.name, "sql": q2.sql[:80], "type": "query"})
    from app.models import DatasetColumn
    owned_datasets = db.query(Dataset.id, Dataset.name).filter(Dataset.project_id.in_(owned_ids)).all()
    ds_name = {d.id: d.name for d in owned_datasets}
    owned_ds_ids = list(ds_name.keys())
    if owned_ds_ids:
        for dc in db.query(DatasetColumn).filter(DatasetColumn.dataset_id.in_(owned_ds_ids), DatasetColumn.name.ilike(like)).limit(20):
            results["columns"].append({"dataset_id": dc.dataset_id, "dataset_name": ds_name.get(dc.dataset_id, ""),
                                       "name": dc.name, "type": "column"})
    return results


# ── Export ────────────────────────────────────────────────────────────────
@router.post("/export")
def export_data(payload: ExportRequest, user=Depends(get_current_user), db: Session = Depends(get_db)):
    if payload.dataset_id:
        ds = get_dataset_for_user(db, payload.dataset_id, user.id)
        df = load_dataset_df(ds)
        if payload.limit and len(df) > payload.limit:
            df = df.head(payload.limit)
        path, fname = export_service.export_dataframe(df, payload.format, user_id=user.id)
    elif payload.sql and payload.project_id:
        from app.services import sql_engine
        from app.repositories.dataset_repo import get_project_for_user
        from app.models import Dataset
        get_project_for_user(db, payload.project_id, user.id)  # tenant check
        tables = {}
        for d in db.query(Dataset).filter(Dataset.project_id == payload.project_id).all():
            tables[d.name] = load_dataset_df(d)
            tables[d.id] = tables[d.name]
        result = sql_engine.execute_sql(payload.sql, tables, limit=payload.limit)
        path, fname = export_service.export_sql_result(result.columns, result.rows, payload.format, user_id=user.id)
    else:
        raise NotFoundError("Provide dataset_id or sql + project_id to export.")
    return {"file": fname, "url": f"/api/v1/export/download/{fname}", "format": payload.format}


@router.get("/export/download/{fname}")
def download_export(fname: str, user=Depends(get_current_user)):
    # Per-user export directory; basename prevents path traversal; no cross-user access.
    safe = Path(fname).name
    if safe != fname or not safe:
        raise NotFoundError("Export file not found or expired.")
    base = Path(settings.export_dir)
    user_dir = base / str(user.id)
    candidate = user_dir / safe
    if candidate.exists():
        return FileResponse(candidate, filename=safe)
    raise NotFoundError("Export file not found or expired.")


# ── Jobs ──────────────────────────────────────────────────────────────────
@router.get("/jobs")
def list_jobs(user=Depends(get_current_user), db: Session = Depends(get_db)):
    from app.models import Job
    jobs = db.query(Job).filter(Job.user_id == user.id).order_by(Job.created_at.desc()).limit(100).all()
    return {"jobs": [_j(j) for j in jobs]}


@router.get("/jobs/{job_id}")
def get_job(job_id: str, user=Depends(get_current_user), db: Session = Depends(get_db)):
    from app.models import Job
    j = db.query(Job).filter(Job.id == job_id, Job.user_id == user.id).first()
    if not j:
        raise NotFoundError("Job not found.")
    return {"job": _j(j)}


def _j(j) -> dict:
    return {
        "id": j.id, "name": j.name, "task": j.task,
        "status": j.status.value if hasattr(j.status, "value") else j.status,
        "progress": j.progress, "result": j.result, "error": j.error,
        "created_at": j.created_at.isoformat() if j.created_at else None,
        "completed_at": j.completed_at.isoformat() if j.completed_at else None,
    }


# ── Meta / Health ─────────────────────────────────────────────────────────
@router.get("/health")
def health():
    return {"status": "ok", "app": "nexus-data", "time": datetime.now(timezone.utc).replace(tzinfo=None).isoformat() + "Z"}


@router.get("/ready")
def ready(db: Session = Depends(get_db)):
    from fastapi.responses import JSONResponse
    try:
        db.execute(__import__("sqlalchemy").text("SELECT 1"))
        return JSONResponse(status_code=200, content={"status": "ready", "database": "connected"})
    except Exception:
        return JSONResponse(status_code=503, content={"status": "not_ready", "database": "error"})