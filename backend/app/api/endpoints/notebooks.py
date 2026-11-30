from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.core.database import get_db
from app.core.errors import NotFoundError
from app.models import Notebook
from app.repositories.dataset_repo import get_dataset_for_user, load_dataset_df
from app.repositories.dataset_repo import get_project_for_user
from app.schemas import CellUpload, NotebookCreate, NotebookUpdate
from app.services import notebook as nb

router = APIRouter(prefix="/notebooks", tags=["notebooks"])


@router.get("")
def list_notebooks(user=Depends(get_current_user), db: Session = Depends(get_db)):
    from app.models import Project
    books = db.query(Notebook).join(Project, Notebook.project_id == Project.id).filter(
        Project.owner_id == user.id
    ).order_by(Notebook.updated_at.desc()).all()
    return {"notebooks": [_n(b) for b in books]}


@router.post("")
def create_notebook(payload: NotebookCreate, user=Depends(get_current_user), db: Session = Depends(get_db)):
    if not payload.project_id:
        from app.core.errors import ValidationError
        raise ValidationError("project_id is required.")
    get_project_for_user(db, payload.project_id, user.id)  # tenant check
    b = Notebook(project_id=payload.project_id, name=payload.name.strip(),
                 cells=[
                     {"type": "markdown", "source": "## Welcome\n\nRun Python to analyse your dataset. `df` is preloaded when a dataset is attached."}
                 ])
    db.add(b)
    db.commit()
    db.refresh(b)
    return {"notebook": _n(b)}


@router.get("/{notebook_id}")
def get_notebook(notebook_id: str, user=Depends(get_current_user), db: Session = Depends(get_db)):
    return {"notebook": _n(_owned_notebook(db, notebook_id, user))}


@router.patch("/{notebook_id}")
def update_notebook(notebook_id: str, payload: NotebookUpdate,
                    user=Depends(get_current_user), db: Session = Depends(get_db)):
    b = _owned_notebook(db, notebook_id, user)
    if payload.name is not None:
        b.name = payload.name.strip()
    if payload.cells is not None:
        b.cells = payload.cells
        b.version += 1
    db.commit()
    db.refresh(b)
    return {"notebook": _n(b)}


@router.delete("/{notebook_id}")
def delete_notebook(notebook_id: str, user=Depends(get_current_user), db: Session = Depends(get_db)):
    b = _owned_notebook(db, notebook_id, user)
    db.delete(b)
    db.commit()
    return {"ok": True}


@router.get("/execution-status")
def notebook_execution_status(user=Depends(get_current_user)):
    """Whether notebook execution is enabled (disabled by default for beta)."""
    from app.core.config import settings
    return {"enabled": settings.NOTEBOOK_EXECUTION_ENABLED,
            "note": "Notebook execution is disabled by default; restricted subprocess is not a hard security boundary."}


@router.post("/run-cell")
def run_cell(payload: CellUpload, user=Depends(get_current_user), db: Session = Depends(get_db)):
    """Execute a notebook cell.

    SECURITY: gated by NOTEBOOK_EXECUTION_ENABLED (default False). Restricted
    subprocess is not a hard security boundary; public execution disabled.
    API bypass returns a clear error and never executes.
    """
    from app.core.config import settings
    from app.core.errors import AppError
    if not settings.NOTEBOOK_EXECUTION_ENABLED:
        raise AppError("Notebook execution is disabled on this deployment.", code="notebook_disabled", status_code=503)
    dataset = None
    if payload.dataset_id:
        ds = get_dataset_for_user(db, payload.dataset_id, user.id)   # tenant check
        dataset = load_dataset_df(ds)
    # length cap
    if len(payload.code or "") > 100_000:
        from app.core.errors import ValidationError
        raise ValidationError("Cell code too long.")
    result = nb.execute_cell(payload.code, dataset)
    return {"output": result}


def _owned_notebook(db, notebook_id, user):
    from app.models import Project
    q = db.query(Notebook).filter(Notebook.id == notebook_id)
    b = q.first()
    if not b:
        raise NotFoundError("Notebook not found.")
    if not b.project_id:
        raise NotFoundError("Notebook not found.")
    proj = db.query(Project).filter(Project.id == b.project_id).first()
    if not proj or proj.owner_id != user.id:
        raise NotFoundError("Notebook not found.")
    return b


def _n(nb_: Notebook) -> dict:
    return {
        "id": nb_.id, "name": nb_.name, "cells": nb_.cells, "project_id": nb_.project_id,
        "version": nb_.version, "is_favorite": nb_.is_favorite,
        "created_at": nb_.created_at.isoformat() if nb_.created_at else None,
        "updated_at": nb_.updated_at.isoformat() if nb_.updated_at else None,
    }