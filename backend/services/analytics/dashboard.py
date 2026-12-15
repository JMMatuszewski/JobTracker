from datetime import datetime

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from backend.models.tracking import JobOffer, RecruitmentEvent, StatusHistory
from backend.services.analytics.milestones import indicators, milestones
from backend.services.analytics.queries import upcoming_query


def dashboard(db: Session, uid: int, now: datetime) -> dict:
    progress = milestones(uid, now)
    flags = indicators(progress, now)
    stmt = (
        select(
            func.count(JobOffer.id).label("total"),
            *(func.count().filter(expr).label(key) for key, expr in flags.items()),
        )
        .select_from(JobOffer)
        .outerjoin(progress, progress.c.offer_id == JobOffer.id)
        .where(JobOffer.user_id == uid, JobOffer.deleted_at.is_(None))
    )
    result = dict(db.execute(stmt).mappings().one())
    result["conversion"] = (
        round(100 * result["converted"] / result["applied"], 2) if result["applied"] else None
    )
    recent = (
        select(JobOffer.title, StatusHistory.status, StatusHistory.created_at)
        .join_from(StatusHistory, JobOffer)
        .where(
            JobOffer.user_id == uid, JobOffer.deleted_at.is_(None), StatusHistory.created_at <= now
        )
        .order_by(StatusHistory.created_at.desc(), StatusHistory.id.desc())
        .limit(8)
    )
    result["recent"] = [dict(r) for r in db.execute(recent).mappings()]
    upcoming = upcoming_query(uid, now).order_by(RecruitmentEvent.start, RecruitmentEvent.id)
    result["upcoming"] = [
        {"id": e.id, "title": e.title, "start": e.start} for e in db.scalars(upcoming)
    ]
    return result
