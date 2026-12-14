from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from backend.api.dependencies import DatabaseSession
from backend.api.v1.endpoints.auth import Admin, CurrentUser, commit
from backend.models.tracking import (
    Company,
    StatusHistory,
    Technology,
)
from backend.schemas.tracking import OfferInput, Status
from backend.services.attachments import cleanup, offer_files
from backend.services.offers import columns, dictionary, owned, persist, serialize
from backend.utils.datetime import utc_now

router = APIRouter(tags=["Job offers"])


def save(db, user, data, obj=None):
    try:
        obj = persist(db, user, data, obj)
        commit(db)
    except IntegrityError as exc:
        db.rollback()
        if getattr(exc.orig, "sqlite_errorname", None) != "SQLITE_CONSTRAINT_UNIQUE":
            raise
        raise HTTPException(409, "Duplicate offer URL") from None
    return serialize(db, obj)


@router.post("/job-offers", status_code=201)
def create(data: OfferInput, user: CurrentUser, db: DatabaseSession):
    return save(db, user, data)


@router.get("/job-offers/{oid}")
def get(oid: int, user: CurrentUser, db: DatabaseSession):
    return serialize(db, owned(db, user, oid))


@router.put("/job-offers/{oid}")
def edit(oid: int, data: OfferInput, user: CurrentUser, db: DatabaseSession):
    return save(db, user, data, owned(db, user, oid))


@router.delete("/job-offers/{oid}")
def remove(oid: int, user: CurrentUser, db: DatabaseSession, permanent: bool = False):
    obj = owned(db, user, oid)
    keys = offer_files(db, oid) if permanent else []
    if permanent:
        if not obj.deleted_at:
            raise HTTPException(409, "Soft delete first")
        db.delete(obj)
    else:
        obj.deleted_at = utc_now()
    db.commit()
    cleanup(keys)
    return {"ok": True}


@router.post("/job-offers/{oid}/restore")
def restore(oid: int, user: CurrentUser, db: DatabaseSession):
    obj = owned(db, user, oid)
    obj.deleted_at = None
    db.commit()
    return serialize(db, obj)


class StatusInput(BaseModel):
    status: Status
    notes: str = ""


@router.patch("/job-offers/{oid}/status")
def status_change(oid: int, data: StatusInput, user: CurrentUser, db: DatabaseSession):
    obj = owned(db, user, oid)
    if obj.status != data.status:
        obj.status = data.status
        db.add(StatusHistory(offer_id=oid, status=data.status, notes=data.notes))
        db.commit()
    return serialize(db, obj)


@router.get("/job-offers/{oid}/history")
def history(oid: int, user: CurrentUser, db: DatabaseSession):
    owned(db, user, oid)
    return [
        columns(h)
        for h in db.scalars(
            select(StatusHistory).where(StatusHistory.offer_id == oid).order_by(StatusHistory.id)
        )
    ]


@router.get("/companies")
def companies(user: CurrentUser, db: DatabaseSession):
    return [columns(c) for c in db.scalars(select(Company).order_by(Company.name))]


@router.get("/technologies")
def technologies(user: CurrentUser, db: DatabaseSession):
    return [columns(c) for c in db.scalars(select(Technology).order_by(Technology.name))]


@router.post("/admin/technologies")
def add_technology(name: str, user: Admin, db: DatabaseSession):
    tid = dictionary(db, Technology, name)
    commit(db)
    return {"id": tid}
