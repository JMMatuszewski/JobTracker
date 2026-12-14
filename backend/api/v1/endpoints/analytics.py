from collections import Counter
from datetime import timedelta

from fastapi import APIRouter
from sqlalchemy import select

from backend.api.dependencies import DatabaseSession
from backend.api.v1.endpoints.auth import CurrentUser
from backend.api.v1.endpoints.job_offers import serialize
from backend.models.tracking import JobOffer, RecruitmentEvent, StatusHistory
from backend.services.analytics.salary import salary_summary
from backend.utils.datetime import utc_now

router = APIRouter(tags=["Analytics"])


@router.get("/analytics")
def analytics(
    user: CurrentUser,
    db: DatabaseSession,
    category: str = "",
    technology: str = "",
    status: str = "",
    location: str = "",
):
    rows = [
        serialize(db, o)
        for o in db.scalars(
            select(JobOffer).where(JobOffer.user_id == user.id, JobOffer.deleted_at.is_(None))
        )
    ]
    rows = [
        r
        for r in rows
        if (not category or category in r["categories"])
        and (
            not technology or technology in r["required_technologies"] + r["optional_technologies"]
        )
        and (not status or r["status"] == status)
        and (not location or r["location"] == location)
    ]
    ids = [r["id"] for r in rows]
    history = list(db.scalars(select(StatusHistory).where(StatusHistory.offer_id.in_(ids))))
    counts = {
        key: dict(
            Counter(
                v for r in rows for v in (r[key] if isinstance(r[key], list) else [r[key]]) if v
            )
        )
        for key in [
            "categories",
            "seniorities",
            "work_arrangements",
            "location",
            "source",
            "required_technologies",
            "optional_technologies",
            "status",
        ]
    }
    funnel = {
        s: len({h.offer_id for h in history if h.status == s}) for s in {h.status for h in history}
    }
    now = utc_now()
    upcoming = list(
        db.scalars(
            select(RecruitmentEvent).where(
                RecruitmentEvent.offer_id.in_(ids),
                RecruitmentEvent.start >= now,
                RecruitmentEvent.start <= now + timedelta(days=7),
                RecruitmentEvent.status == "scheduled",
            )
        )
    )
    return {
        "salary_summary": salary_summary(rows),
        "total": len(rows),
        "active": sum(r["availability"] == "Active" for r in rows),
        "applied": funnel.get("Applied", 0),
        "upcoming": len(upcoming),
        "counts": counts,
        "funnel": funnel,
        "offers": rows,
        "attention": {
            "expiring": [
                r["id"]
                for r in rows
                if r["expiration_date"]
                and now.date() <= r["expiration_date"] <= now.date() + timedelta(days=3)
            ],
            "high_rated": [
                r["id"] for r in rows if (r["attractiveness"] or 0) >= 4 and r["status"] == "Saved"
            ],
        },
    }
