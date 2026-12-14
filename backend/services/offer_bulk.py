from typing import Annotated, Literal

from fastapi import HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from backend.models.tracking import StatusHistory
from backend.schemas.tracking import Availability, Status
from backend.services.attachments import cleanup, offer_files
from backend.services.offer_queries import selected
from backend.services.offers import begin_batch
from backend.utils.datetime import utc_now

OfferId = Annotated[int, Field(strict=True, gt=0, le=2**63 - 1)]


class BulkChange(BaseModel):
    ids: list[OfferId] = Field(min_length=1, max_length=1000)
    action: Literal["status", "availability", "delete", "restore", "permanent"]
    status: Status | None = None
    availability: Availability | None = None


def apply_bulk(db: Session, uid: int, change: BulkChange) -> int:
    action = change.action
    if action in ("status", "availability") and getattr(change, action) is None:
        raise HTTPException(422, "Missing bulk value")
    begin_batch(db)
    rows = selected(db, uid, change.ids, action in ("restore", "permanent"))
    keys = []
    now = utc_now()
    for offer in rows:
        if action == "status":
            if offer.status != change.status:
                offer.status = change.status
                db.add(StatusHistory(offer_id=offer.id, status=offer.status))
        elif action == "availability":
            offer.availability = change.availability
        elif action == "permanent":
            keys.extend(offer_files(db, offer.id))
            db.delete(offer)
        else:
            offer.deleted_at = now if action == "delete" else None
    db.commit()
    cleanup(keys)
    return len(rows)
