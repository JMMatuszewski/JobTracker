from pathlib import Path
from typing import Annotated
from uuid import uuid4

from fastapi import APIRouter, File, HTTPException, UploadFile
from fastapi.encoders import jsonable_encoder
from fastapi.responses import FileResponse
from sqlalchemy import select

from backend.api.dependencies import DatabaseSession
from backend.api.v1.endpoints.auth import CurrentUser
from backend.api.v1.endpoints.job_offers import columns, owned
from backend.core.config import PROJECT_ROOT, get_settings
from backend.models.tracking import EventAttachment, EventHistory, JobOffer, RecruitmentEvent
from backend.schemas.tracking import EventInput

router = APIRouter(tags=["Recruitment"])


def event_owned(db, user, eid):
    event = db.get(RecruitmentEvent, eid)
    if not event:
        raise HTTPException(404, "Event not found")
    owned(db, user, event.offer_id)
    return event


def values(data):
    out = data.model_dump()
    out["meeting_url"] = str(data.meeting_url) if data.meeting_url else ""
    out["email"] = str(data.email) if data.email else ""
    return out


@router.get("/recruitment")
def events(user: CurrentUser, db: DatabaseSession):
    return [
        columns(e)
        for e in db.scalars(
            select(RecruitmentEvent)
            .join(JobOffer)
            .where(JobOffer.user_id == user.id, JobOffer.deleted_at.is_(None))
            .order_by(RecruitmentEvent.start)
        )
    ]


@router.post("/recruitment", status_code=201)
def create(data: EventInput, user: CurrentUser, db: DatabaseSession):
    owned(db, user, data.offer_id)
    event = RecruitmentEvent(**values(data))
    db.add(event)
    db.flush()
    db.add(EventHistory(event_id=event.id, snapshot=jsonable_encoder(columns(event))))
    db.commit()
    return columns(event)


@router.put("/recruitment/{eid}")
def edit(eid: int, data: EventInput, user: CurrentUser, db: DatabaseSession):
    event = event_owned(db, user, eid)
    owned(db, user, data.offer_id)
    for k, v in values(data).items():
        setattr(event, k, v)
    db.add(EventHistory(event_id=eid, snapshot=jsonable_encoder(columns(event))))
    db.commit()
    return columns(event)


@router.delete("/recruitment/{eid}")
def remove(eid: int, user: CurrentUser, db: DatabaseSession):
    event = event_owned(db, user, eid)
    db.delete(event)
    db.commit()
    return {"ok": True}


@router.get("/recruitment/{eid}/history")
def history(eid: int, user: CurrentUser, db: DatabaseSession):
    event_owned(db, user, eid)
    return [
        columns(h) for h in db.scalars(select(EventHistory).where(EventHistory.event_id == eid))
    ]


def folder():
    p = PROJECT_ROOT / "data" / "uploads" / get_settings().environment.value
    p.mkdir(parents=True, exist_ok=True)
    return p


@router.post("/recruitment/{eid}/attachments")
def upload(
    eid: int,
    user: CurrentUser,
    db: DatabaseSession,
    file: Annotated[UploadFile, File()],
):
    event_owned(db, user, eid)
    content = file.file.read(10 * 1024 * 1024 + 1)
    if len(content) > 10 * 1024 * 1024:
        raise HTTPException(413, "File too large")
    key = uuid4().hex
    path = folder() / key
    path.write_bytes(content)
    item = EventAttachment(
        event_id=eid, filename=Path(file.filename or "file").name[:255], storage_key=key
    )
    db.add(item)
    try:
        db.commit()
    except Exception:
        path.unlink(missing_ok=True)
        raise
    return {"id": item.id, "filename": item.filename}


@router.get("/recruitment/{eid}/attachments")
def attachments(eid: int, user: CurrentUser, db: DatabaseSession):
    event_owned(db, user, eid)
    return [
        {"id": a.id, "filename": a.filename}
        for a in db.scalars(select(EventAttachment).where(EventAttachment.event_id == eid))
    ]


@router.get("/recruitment/{eid}/attachments/{aid}")
def download(eid: int, aid: int, user: CurrentUser, db: DatabaseSession):
    event_owned(db, user, eid)
    a = db.get(EventAttachment, aid)
    if not a or a.event_id != eid or not (folder() / a.storage_key).is_file():
        raise HTTPException(404, "Attachment not found")
    return FileResponse(
        folder() / a.storage_key, filename=a.filename, media_type="application/octet-stream"
    )
