"""Shared history definitions for dashboard links and analytics cohorts."""

from datetime import datetime, timedelta
from typing import Literal

from sqlalchemy import and_, case, func, select
from sqlalchemy.sql import Subquery

from backend.models.tracking import JobOffer as Offer
from backend.models.tracking import StatusHistory as History

Focus = Literal[
    "",
    "active",
    "saved",
    "applied",
    "awaiting",
    "converted",
    "offers_received",
    "accepted",
    "expiring",
    "no_response",
    "high_rated",
]
INTERVIEW = ("HR Interview", "Technical Interview")
RESPONSE = (
    *INTERVIEW,
    "Recruitment Task",
    "Awaiting Decision",
    "Offer Received",
    "Accepted",
    "Rejected",
)
TERMINAL = ("Accepted", "Rejected", "Withdrawn")


def milestones(uid: int, now: datetime) -> Subquery:
    # First application per offer, followed by the first qualifying observation
    # of each outcome. Earlier stages are never inferred from later ones.
    source = (
        select(History.offer_id, History.created_at, History.status)
        .join(Offer)
        .where(Offer.user_id == uid, Offer.deleted_at.is_(None), History.created_at <= now)
        .cte()
    )
    h = source.c
    applications = (
        select(h.offer_id, func.min(h.created_at).label("applied"))
        .where(h.status == "Applied")
        .group_by(h.offer_id)
        .subquery()
    )
    applied = applications.c.applied

    def first(*statuses: str, after: bool = True):
        match = h.status.in_(statuses)
        if after:
            match = and_(match, h.created_at > applied)
        return func.min(case((match, h.created_at)))

    return (
        select(
            h.offer_id,
            applied,
            first(*RESPONSE).label("response"),
            first(*INTERVIEW).label("interview"),
            first(*TERMINAL).label("terminal"),
            first("Offer Received").label("offer"),
            first("Accepted").label("acceptance"),
            first("Rejected").label("rejection"),
            first("Withdrawn").label("withdrawal"),
            first("Offer Received", after=False).label("offers_received"),
            first("Accepted", after=False).label("accepted"),
        )
        .outerjoin(applications, applications.c.offer_id == h.offer_id)
        .group_by(h.offer_id, applied)
        .subquery()
    )


def availability(today):
    return case(
        ((Offer.expiration_date < today) & (Offer.availability != "Withdrawn"), "Expired"),
        else_=Offer.availability,
    )


def indicators(progress: Subquery, now: datetime) -> dict:
    m = progress.c
    active = availability(now.date()) == "Active"
    saved = Offer.status == "Saved"
    awaiting = (Offer.status == "Applied") & m.applied.is_not(None) & m.response.is_(None)
    return {
        "active": active,
        "saved": saved,
        "applied": m.applied.is_not(None),
        "awaiting": awaiting,
        "converted": m.offer.is_not(None),
        "offers_received": m.offers_received.is_not(None),
        "accepted": m.accepted.is_not(None),
        "expiring": active
        & Offer.expiration_date.between(now.date(), now.date() + timedelta(days=3)),
        "no_response": awaiting & (m.applied <= now - timedelta(days=14)),
        "high_rated": saved & (Offer.attractiveness >= 4) & m.applied.is_(None),
    }
