from typing import Annotated, Literal

from fastapi import APIRouter, Depends, Response, UploadFile
from pydantic import BaseModel, Field
from sqlalchemy import func, select

from backend.api.dependencies import DatabaseSession
from backend.api.v1.endpoints.auth import CurrentUser
from backend.services.offer_bulk import BulkChange, OfferId, apply_bulk
from backend.services.offer_csv import MAX_BYTES, export_csv, import_csv
from backend.services.offer_queries import Filters, matching, selected, suggestions
from backend.services.offers import serialize

router = APIRouter(prefix="/job-offers", tags=["Job offers"])


@router.get("")
def offers(
    user: CurrentUser,
    db: DatabaseSession,
    filters: Annotated[Filters, Depends()],
    offset: int = 0,
    limit: int = 100,
    paged: bool = False,
):
    stmt = matching(user.id, filters)
    rows = [
        serialize(db, o)
        for o in db.scalars(stmt.offset(max(0, offset)).limit(max(1, min(limit, 1000))))
    ]
    if not paged:
        return rows
    total = db.scalar(select(func.count()).select_from(stmt.order_by(None).subquery()))
    return {"items": rows, "total": total}


@router.get("/suggestions")
def choices(user: CurrentUser, db: DatabaseSession):
    return suggestions(db, user.id)


@router.post("/bulk")
def bulk(change: BulkChange, user: CurrentUser, db: DatabaseSession):
    return {"processed": apply_bulk(db, user.id, change)}


def download(content: bytes, name: str) -> Response:
    return Response(
        content,
        media_type="text/csv",
        headers={
            "Content-Disposition": f'attachment; filename="{name}.csv"',
            "Cache-Control": "no-store",
        },
    )


@router.get("/template")
def template(user: CurrentUser, db: DatabaseSession):
    return download(export_csv(db, []), "job-offers-template")


class ExportRequest(BaseModel):
    filters: Filters = Field(default_factory=Filters)
    ids: list[OfferId] | None = Field(default=None, min_length=1, max_length=1000)


@router.post("/export")
def export(data: ExportRequest, user: CurrentUser, db: DatabaseSession):
    rows = (
        selected(db, user.id, data.ids, data.filters.deleted)
        if data.ids is not None
        else db.scalars(matching(user.id, data.filters))
    )
    return download(export_csv(db, rows), "job-offers")


@router.post("/import")
def upload(
    file: UploadFile,
    user: CurrentUser,
    db: DatabaseSession,
    confirm: bool = False,
    mode: Literal["strict", "skip"] = "strict",
):
    return import_csv(db, user, file.file.read(MAX_BYTES + 1), confirm=confirm, skip=mode == "skip")
