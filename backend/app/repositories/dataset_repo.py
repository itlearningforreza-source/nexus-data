from __future__ import annotations

from sqlalchemy.orm import Session

from app.core.errors import ForbiddenError, NotFoundError
from app.models import Dataset, Project
from app.services.datastore import load_canonical
from app.core.database import SessionLocal


def get_project_for_user(db: Session, project_id: str, user_id: int | None) -> Project:
    """Return a project the user owns. Strict tenant isolation.

    Raises NotFoundError if absent and ForbiddenError if not owned. We require
    an explicit matching owner; ownerless (NULL) projects are not accessible.
    """
    project = db.query(Project).filter(Project.id == project_id, Project.is_archived == False).first()
    if not project:
        raise NotFoundError("Project not found.")
    if user_id is None or project.owner_id != user_id:
        # Do not leak existence across tenants.
        raise ForbiddenError("You do not have access to this project.")
    return project


def get_dataset_for_user(db: Session, dataset_id: str, user_id: int | None) -> Dataset:
    """Return a dataset whose project is owned by the user. Strict tenant isolation."""
    dataset = db.query(Dataset).filter(Dataset.id == dataset_id).first()
    if not dataset:
        raise NotFoundError("Dataset not found.")
    project = db.query(Project).filter(Project.id == dataset.project_id).first()
    if not project:
        raise NotFoundError("Dataset not found.")
    if user_id is None or project.owner_id != user_id:
        raise ForbiddenError("You do not have access to this dataset.")
    return dataset


def load_dataset_df(dataset: Dataset):
    return load_canonical(dataset.file_id)


def dataset_dict(dataset: Dataset) -> dict:
    return {
        "id": dataset.id,
        "project_id": dataset.project_id,
        "name": dataset.name,
        "description": dataset.description,
        "source_type": dataset.source_type,
        "original_filename": dataset.original_filename,
        "format": dataset.format,
        "version": dataset.version,
        "row_count": dataset.row_count,
        "column_count": dataset.column_count,
        "size_bytes": dataset.size_bytes,
        "quality_score": dataset.quality_score,
        "tags": dataset.tags or [],
        "is_favorite": dataset.is_favorite,
        "created_at": dataset.created_at.isoformat() if dataset.created_at else None,
        "updated_at": dataset.updated_at.isoformat() if dataset.updated_at else None,
    }