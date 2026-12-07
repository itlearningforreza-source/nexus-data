from __future__ import annotations

import html
import logging
from datetime import datetime, timezone

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.core.database import get_db
from app.core.errors import NotFoundError
from app.models import Chart, Report
from app.repositories.dataset_repo import get_dataset_for_user, load_dataset_df
from app.repositories.dataset_repo import get_project_for_user
from app.schemas import ReportCreate, ReportUpdate
from app.services import export as export_service
from app.services.charts import _agg as chart_agg, _f as chart_f

logger = logging.getLogger("nexus")

router = APIRouter(prefix="/reports", tags=["reports"])


@router.get("")
def list_reports(user=Depends(get_current_user), db: Session = Depends(get_db)):
    from app.models import Project
    reports = db.query(Report).join(Project, Report.project_id == Project.id).filter(
        Project.owner_id == user.id
    ).order_by(Report.updated_at.desc()).all()
    return {"reports": [_r(r) for r in reports]}


@router.post("")
def create_report(payload: ReportCreate, user=Depends(get_current_user), db: Session = Depends(get_db)):
    get_project_for_user(db, payload.project_id, user.id)  # tenant check
    r = Report(project_id=payload.project_id, name=payload.name.strip(),
               description=payload.description, template=payload.template, sections=[])
    db.add(r)
    db.commit()
    db.refresh(r)
    return {"report": _r(r)}


@router.get("/{report_id}")
def get_report(report_id: str, user=Depends(get_current_user), db: Session = Depends(get_db)):
    return {"report": _r(_owned_report(db, report_id, user))}


@router.patch("/{report_id}")
def update_report(report_id: str, payload: ReportUpdate,
                  user=Depends(get_current_user), db: Session = Depends(get_db)):
    r = _owned_report(db, report_id, user)
    if payload.name is not None:
        r.name = payload.name.strip()
    if payload.description is not None:
        r.description = payload.description
    if payload.sections is not None:
        r.sections = payload.sections
        r.version += 1
    if payload.template is not None:
        r.template = payload.template
    db.commit()
    db.refresh(r)
    return {"report": _r(r)}


@router.delete("/{report_id}")
def delete_report(report_id: str, user=Depends(get_current_user), db: Session = Depends(get_db)):
    r = _owned_report(db, report_id, user)
    db.delete(r)
    db.commit()
    return {"ok": True}


@router.post("/{report_id}/preview")
def preview_report(report_id: str, user=Depends(get_current_user), db: Session = Depends(get_db)):
    r = _owned_report(db, report_id, user)
    rendered = _render_sections(r.sections, db, user)
    return {"html": rendered}


@router.post("/{report_id}/export")
def export_report(report_id: str, fmt: str = "html", user=Depends(get_current_user), db: Session = Depends(get_db)):
    r = _owned_report(db, report_id, user)
    if fmt not in ("html", "pdf"):
        from app.core.errors import ValidationError
        raise ValidationError("format must be 'html' or 'pdf'.")
    blocks = _render_sections(r.sections, db, user)
    report_meta = {"name": r.name, "generated_at": datetime.now(timezone.utc).replace(tzinfo=None).isoformat()}
    if fmt == "pdf":
        path, fname = export_service.report_export_pdf(report_meta, blocks, user_id=user.id)
    else:
        path, fname = export_service.report_export_html(report_meta, blocks, user_id=user.id)
    return {"file": fname, "url": f"/api/v1/export/download/{fname}", "format": fmt}


def _render_sections(sections: list, db: Session, user) -> list[str]:
    blocks = []
    for sec in sections:
        kind = sec.get("type", sec.get("kind", "paragraph"))
        content = sec.get("content") or sec.get("text") or ""
        content = content if isinstance(content, str) else str(content)
        safe = html.escape(content)
        if kind == "title":
            blocks.append(f"<h1>{safe}</h1>")
        elif kind in ("paragraph", "text"):
            blocks.append(f"<p>{safe}</p>")
        elif kind == "kpi":
            dataset_id = sec.get("dataset_id") or (sec.get("config") or {}).get("dataset_id")
            if dataset_id:
                try:
                    ds = get_dataset_for_user(db, dataset_id, user.id)
                except Exception as e:
                    logger.warning("Failed to get dataset for report: %s", e)
                    ds = None
                if ds:
                    df = load_dataset_df(ds)
                    col = sec.get("column") or (sec.get("config") or {}).get("column")
                    agg = sec.get("aggregation") or (sec.get("config") or {}).get("aggregation", "sum")
                    if col and col in df.columns:
                        try:
                            val = chart_agg(df, col, agg)
                            blocks.append(
                                f'<div class="kpi"><div class="v">{val:,.0f}</div>'
                                f'<div class="l">{html.escape(str(col))} ({html.escape(str(agg))})</div></div>'
                            )
                        except Exception as e:
                            logger.warning("Failed to compute KPI: %s", e)
                    else:
                        blocks.append(f'<div class="kpi"><div class="v">{len(df):,}</div><div class="l">rows</div></div>')
        elif kind == "chart":
            chart_id = sec.get("chart_id") or (sec.get("config") or {}).get("chart_id")
            if chart_id:
                c = _owned_chart(db, chart_id, user)
                if c and c.data and c.data.get("data"):
                    table = _chart_table(c.data["data"])
                    if table:
                        blocks.append(table)
        elif kind == "table":
            dataset_id = sec.get("dataset_id") or (sec.get("config") or {}).get("dataset_id")
            columns = sec.get("columns") or (sec.get("config") or {}).get("columns") or []
            if dataset_id and columns:
                try:
                    ds = get_dataset_for_user(db, dataset_id, user.id)
                    df = load_dataset_df(ds)
                    cols = [c for c in columns if c in df.columns]
                    if cols:
                        sub = df[cols].head(100).fillna("")
                        blocks.append(sub.to_html(index=False, border=1, classes="nexus-table", escape=True))
                except Exception as e:
                    logger.warning("Failed to render table: %s", e)
        elif kind == "ai_insight":
            blocks.append(f'<div class="block"><p>{safe}</p></div>')
        else:
            blocks.append(f"<p>{safe}</p>")
    return blocks


def _owned_chart(db, chart_id, user):
    from app.models import Project
    return db.query(Chart).join(Project, Chart.project_id == Project.id).filter(
        Chart.id == chart_id, Project.owner_id == user.id
    ).first()


def _chart_table(data: dict) -> str | None:
    esc = html.escape
    if "labels" in data and "values" in data:
        labels = data["labels"]
        values = data["values"]
        rows = "".join(f"<tr><td>{esc(str(labels[i]))}</td><td>{values[i]:,}</td></tr>" for i in range(min(len(labels), 30)))
        return f'<table><tr><th>Category</th><th>Value</th></tr>{rows}</table>'
    if "columns" in data and "rows" in data:
        header = "".join(f"<th>{esc(str(c))}</th>" for c in data["columns"])
        body = "".join("<tr>" + "".join(f"<td>{esc(str(c))}</td>" for c in rw) + "</tr>" for rw in data["rows"][:50])
        return f"<table><tr>{header}</tr>{body}</table>"
    return None


def _owned_report(db, report_id, user):
    from app.models import Project
    r = db.query(Report).join(Project, Report.project_id == Project.id).filter(
        Report.id == report_id, Project.owner_id == user.id
    ).first()
    if not r:
        raise NotFoundError("Report not found.")
    return r


def _r(r: Report) -> dict:
    return {
        "id": r.id, "name": r.name, "description": r.description, "sections": r.sections,
        "template": r.template, "project_id": r.project_id, "version": r.version,
        "is_favorite": r.is_favorite,
        "created_at": r.created_at.isoformat() if r.created_at else None,
        "updated_at": r.updated_at.isoformat() if r.updated_at else None,
    }