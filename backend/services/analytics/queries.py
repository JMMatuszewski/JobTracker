from dataclasses import dataclass
from datetime import date, datetime, timedelta
from typing import Any, Literal

from fastapi import HTTPException
from pydantic import Field
from sqlalchemy import func, select
from sqlalchemy.orm import Session, aliased

from backend.models.tracking import (
    Company,
    Contract,
    JobOffer,
    OfferTechnology,
    RecruitmentEvent,
    StatusHistory,
    Technology,
)
from backend.services.analytics.milestones import availability, indicators, milestones
from backend.services.offer_queries import CommonFilters, Filters, matching
from backend.services.offers import GROUPS, columns
from backend.utils.names import normalized_name


class AnalyticsFilters(CommonFilters):
    date_basis: Literal["publication", "creation", "application"] = "publication"
    start_date: date | None = None
    end_date: date | None = None
    company: str = ""
    attractiveness: int | None = Field(default=None, ge=1, le=5)
    chance: int | None = Field(default=None, ge=1, le=5)


@dataclass
class Sample:
    offers: list[dict]
    progress: dict[int, dict]
    stages: dict[int, set[str]]
    attention: dict[str, list[int]]
    upcoming: int
    basis: str


def upcoming_query(uid: int, now: datetime):
    return (
        select(RecruitmentEvent)
        .join(JobOffer)
        .where(
            JobOffer.user_id == uid,
            JobOffer.deleted_at.is_(None),
            RecruitmentEvent.status == "scheduled",
            RecruitmentEvent.start.between(now, now + timedelta(days=7)),
        )
    )


def load_sample(db: Session, uid: int, f: AnalyticsFilters, now: datetime) -> Sample:
    if f.start_date and f.end_date and f.start_date > f.end_date:
        raise HTTPException(422, "Invalid analytics dates")
    base = Filters.model_validate(f.model_dump(include=set(CommonFilters.model_fields)))
    progress = milestones(uid, now)
    client = aliased(Company)
    flags = indicators(progress, now)
    attention = {"expiring": [], "high_rated": [], "no_response": []}
    stmt = (
        matching(uid, base)
        .outerjoin(progress, progress.c.offer_id == JobOffer.id)
        .outerjoin(client, client.id == JobOffer.client_company_id)
    )
    if f.company:
        stmt = stmt.where(func.fold_name(Company.name) == normalized_name(f.company).casefold())
    for name in ("chance", "attractiveness"):
        if (value := getattr(f, name)) is not None:
            stmt = stmt.where(getattr(JobOffer, name) == value)
    basis = {
        "publication": JobOffer.publication_date,
        "creation": func.date(JobOffer.created_at),
        "application": func.date(progress.c.applied),
    }[f.date_basis]
    if f.start_date:
        stmt = stmt.where(basis >= f.start_date.isoformat())
    if f.end_date:
        stmt = stmt.where(basis <= f.end_date.isoformat())
    stmt = stmt.add_columns(
        Company.name,
        client.name,
        availability(now.date()),
        progress,
        *(flags[k].label(k) for k in attention),
    )
    records: dict[int, dict[str, Any]] = {}
    timeline = {}
    for row in db.execute(stmt):
        obj = row[0]
        record = columns(obj)
        record.update(
            company=row[1],
            client_company=row[2],
            availability=row[3],
            contracts=[],
            required_technologies=[],
            optional_technologies=[],
        )
        record.update({field: [] for field in GROUPS})
        timeline[obj.id] = {c.key: row._mapping[c.key] for c in progress.c if c.key != "offer_id"}
        for k, ids in attention.items():
            if row._mapping[k]:
                ids.append(obj.id)
        records[obj.id] = record
    stages = {oid: set() for oid in records}
    if not records:
        return Sample([], timeline, stages, attention, 0, f.date_basis)
    # Fetch each relationship once, avoiding a contract x tag x history product.
    ids = list(records)
    for field, model in GROUPS.items():
        for oid, value in db.execute(
            select(model.offer_id, model.value).where(model.offer_id.in_(ids)).order_by(model.value)
        ):
            records[oid][field].append(value)
    for c in db.scalars(select(Contract).where(Contract.offer_id.in_(ids)).order_by(Contract.id)):
        records[c.offer_id]["contracts"].append(columns(c))
    for oid, required, name in db.execute(
        select(OfferTechnology.offer_id, OfferTechnology.required, Technology.name)
        .join(Technology)
        .where(OfferTechnology.offer_id.in_(ids))
        .order_by(Technology.name)
    ):
        records[oid]["required_technologies" if required else "optional_technologies"].append(name)
    for oid, status in db.execute(
        select(StatusHistory.offer_id, StatusHistory.status)
        .distinct()
        .where(StatusHistory.offer_id.in_(ids), StatusHistory.created_at <= now)
    ):
        stages[oid].add(status)
    upcoming = db.scalar(
        upcoming_query(uid, now)
        .where(RecruitmentEvent.offer_id.in_(ids))
        .with_only_columns(func.count(RecruitmentEvent.id))
    )
    return Sample(list(records.values()), timeline, stages, attention, upcoming, f.date_basis)


def analysis_date(offer: dict, progress: dict, basis: str) -> date | None:
    if basis == "publication":
        return offer.get("publication_date")
    stamp = offer.get("created_at") if basis == "creation" else progress.get("applied")
    return stamp.date() if stamp else None
