"""Private attachment storage. Only generated keys may be used as paths."""

import logging
import re
from collections.abc import Iterable
from pathlib import Path
from uuid import uuid4

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.core.config import PROJECT_ROOT, Environment, get_settings
from backend.models.tracking import EventAttachment, RecruitmentEvent

LIMIT = 10 * 1024 * 1024
logger = logging.getLogger(__name__)


def folder() -> Path:
    directory = PROJECT_ROOT / "data" / "uploads" / get_settings().environment.value
    if directory.resolve() != directory.absolute() or any(
        p.is_symlink() or p.is_junction() for p in (directory, directory.parent)
    ):
        raise RuntimeError("Unsafe upload directory")
    directory.mkdir(parents=True, exist_ok=True)
    return directory


def safe_name(name: str) -> str:
    base = name.replace("\\", "/").split("/")[-1]
    return re.sub(r'[\x00-\x1f\x7f<>:"|?*]', "_", base)[:255].strip(". ") or "attachment"


def stored_file(key: str) -> Path | None:
    if not re.fullmatch("[0-9a-f]{32}", key):
        return None
    path = folder() / key
    return path if not path.is_symlink() and path.is_file() else None


def cleanup(keys: Iterable[str]) -> None:
    for key in keys:
        try:
            if path := stored_file(key):
                path.unlink(missing_ok=True)
        except OSError, RuntimeError:
            logger.warning("Attachment cleanup failed. Check private upload storage.")


def cleanup_testing() -> None:
    if get_settings().environment != Environment.TESTING:
        raise RuntimeError("Attachment reset requires testing")
    cleanup(p.name for p in folder().iterdir())


def offer_files(db: Session, oid: int) -> list[str]:
    return list(
        db.scalars(
            select(EventAttachment.storage_key)
            .join(RecruitmentEvent)
            .where(RecruitmentEvent.offer_id == oid)
        )
    )


def store(db: Session, eid: int, filename: str, content: bytes) -> EventAttachment:
    if len(content) > LIMIT:
        raise HTTPException(413, "File too large")
    key = uuid4().hex
    item = EventAttachment(event_id=eid, filename=safe_name(filename), storage_key=key)
    stream = (folder() / key).open("xb")
    try:
        with stream:
            stream.write(content)
        db.add(item)
        db.commit()
    except Exception:
        db.rollback()
        cleanup([key])
        raise
    return item
