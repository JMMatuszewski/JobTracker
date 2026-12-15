from typing import Annotated, Any

from fastapi import APIRouter, File, HTTPException, UploadFile
from fastapi.encoders import jsonable_encoder
from fastapi.responses import FileResponse
from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.api.dependencies import DatabaseSession
from backend.api.v1.endpoints.auth import CurrentUser
from backend.models.tracking import (
    Company,
    EventAttachment,
    EventHistory,
    JobOffer,
    RecruitmentEvent,
)
from backend.schemas.tracking import EventInput, EventTimes
from backend.services.analytics.queries import upcoming_query
from backend.services.attachments import LIMIT, cleanup, safe_name, store, stored_file
from backend.services.offers import columns, owned
from backend.utils.datetime import utc_now

router = APIRouter(tags=["Recruitment"])
INACTIVE = ("cancelled", "missed")


def event_owned(db: Session, user: CurrentUser, eid: int) -> RecruitmentEvent:
    event = db.scalar(
        select(RecruitmentEvent)
        .join(JobOffer)
        .where(RecruitmentEvent.id == eid, JobOffer.user_id == user.id)
    )
    if not event:
        raise HTTPException(404, "Event not found")
    return event


@router.get("/recruitment/offers")
def offer_choices(user: CurrentUser, db: DatabaseSession) -> list[dict[str, Any]]:
    query = (
        select(JobOffer.id, JobOffer.title, Company.name.label("company"))
        .join(Company, Company.id == JobOffer.company_id)
        .where(JobOffer.user_id == user.id, JobOffer.deleted_at.is_(None))
        .order_by(Company.name, JobOffer.title)
    )
    return [dict(row) for row in db.execute(query).mappings()]


@router.get("/recruitment")
def events(user: CurrentUser, db: DatabaseSession, upcoming: bool = False):
    if upcoming:
        return [
            columns(e)
            for e in db.scalars(upcoming_query(user.id, utc_now()).order_by(RecruitmentEvent.start))
        ]
    return [
        columns(e)
        for e in db.scalars(
            select(RecruitmentEvent)
            .join(JobOffer)
            .where(JobOffer.user_id == user.id, JobOffer.deleted_at.is_(None))
            .order_by(RecruitmentEvent.start)
        )
    ]


def save(
    db: Session,
    user: CurrentUser,
    data: EventTimes,
    event: RecruitmentEvent | None,
    confirm_overlap: bool,
) -> dict[str, Any]:
    changes = data.model_dump()
    if isinstance(data, EventInput):
        offer = owned(db, user, data.offer_id)
        if offer.deleted_at:
            raise HTTPException(404, "Offer not found")
        changes.update(meeting_url=str(data.meeting_url or ""), email=str(data.email or ""))
    before = {"start": event.start, "end": event.end} if event else None
    status = changes.get("status", event.status if event else None)
    if status not in INACTIVE and not confirm_overlap:
        conflict = (
            select(RecruitmentEvent.id)
            .join(JobOffer)
            .where(
                JobOffer.user_id == user.id,
                JobOffer.deleted_at.is_(None),
                RecruitmentEvent.status.not_in(INACTIVE),
                RecruitmentEvent.start < data.end,
                RecruitmentEvent.end > data.start,
            )
        )
        if event:
            conflict = conflict.where(RecruitmentEvent.id != event.id)
        if db.scalar(conflict.limit(1)) is not None:
            raise HTTPException(409, "Schedule overlap")
    if event is None:
        event = RecruitmentEvent(**changes)
        db.add(event)
    else:
        for key, value in changes.items():
            setattr(event, key, value)
    db.flush()
    snapshot = columns(event)
    if before:
        snapshot["previous"] = before
    db.add(EventHistory(event_id=event.id, snapshot=jsonable_encoder(snapshot)))
    db.commit()
    return columns(event)


@router.post("/recruitment", status_code=201)
def create(data: EventInput, user: CurrentUser, db: DatabaseSession, confirm_overlap: bool = False):
    return save(db, user, data, None, confirm_overlap)


@router.put("/recruitment/{eid}")
def edit(
    eid: int,
    data: EventInput,
    user: CurrentUser,
    db: DatabaseSession,
    confirm_overlap: bool = False,
):
    return save(db, user, data, event_owned(db, user, eid), confirm_overlap)


@router.patch("/recruitment/{eid}/times")
def reschedule(
    eid: int,
    data: EventTimes,
    user: CurrentUser,
    db: DatabaseSession,
    confirm_overlap: bool = False,
):
    return save(db, user, data, event_owned(db, user, eid), confirm_overlap)


@router.delete("/recruitment/{eid}")
def remove(eid: int, user: CurrentUser, db: DatabaseSession):
    event = event_owned(db, user, eid)
    keys = list(
        db.scalars(select(EventAttachment.storage_key).where(EventAttachment.event_id == eid))
    )
    db.delete(event)
    db.commit()
    cleanup(keys)
    return {"ok": True}


@router.get("/recruitment/{eid}/history")
def history(eid: int, user: CurrentUser, db: DatabaseSession):
    event_owned(db, user, eid)
    return [
        columns(h)
        for h in db.scalars(
            select(EventHistory).where(EventHistory.event_id == eid).order_by(EventHistory.id)
        )
    ]


@router.post("/recruitment/{eid}/attachments")
def upload(eid: int, user: CurrentUser, db: DatabaseSession, file: Annotated[UploadFile, File()]):
    event_owned(db, user, eid)
    item = store(db, eid, file.filename or "file", file.file.read(LIMIT + 1))
    return {"id": item.id, "filename": item.filename}


@router.get("/recruitment/{eid}/attachments")
def attachments(eid: int, user: CurrentUser, db: DatabaseSession):
    event_owned(db, user, eid)
    return [
        {"id": a.id, "filename": safe_name(a.filename)}
        for a in db.scalars(select(EventAttachment).where(EventAttachment.event_id == eid))
    ]


def attachment(db: Session, user: CurrentUser, eid: int, aid: int) -> EventAttachment:
    event_owned(db, user, eid)
    item = db.get(EventAttachment, aid)
    if not item or item.event_id != eid:
        raise HTTPException(404, "Attachment not found")
    return item


@router.get("/recruitment/{eid}/attachments/{aid}")
def download(eid: int, aid: int, user: CurrentUser, db: DatabaseSession):
    item = attachment(db, user, eid, aid)
    path = stored_file(item.storage_key)
    if not path:
        raise HTTPException(404, "Attachment not found")
    return FileResponse(
        path,
        filename=safe_name(item.filename),
        media_type="application/octet-stream",
        headers={"Cache-Control": "no-store", "X-Content-Type-Options": "nosniff"},
    )


@router.delete("/recruitment/{eid}/attachments/{aid}")
def delete_attachment(eid: int, aid: int, user: CurrentUser, db: DatabaseSession):
    item = attachment(db, user, eid, aid)
    key = item.storage_key
    db.delete(item)
    db.commit()
    cleanup([key])
    return {"ok": True}
