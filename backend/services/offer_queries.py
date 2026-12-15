from typing import Literal

from fastapi import HTTPException
from pydantic import BaseModel
from sqlalchemy import Select, func, select
from sqlalchemy.orm import Session

from backend.models.tracking import (
    Company,
    Contract,
    JobOffer,
    OfferArrangement,
    OfferCategory,
    OfferSeniority,
    OfferTechnology,
    Technology,
)
from backend.services.analytics.milestones import Focus, availability, indicators, milestones
from backend.utils.datetime import utc_now
from backend.utils.names import normalized_name


class CommonFilters(BaseModel):
    q: str = ""
    status: str = ""
    availability: str = ""
    location: str = ""
    category: str = ""
    seniority: str = ""
    arrangement: str = ""
    technology: str = ""
    technology_role: Literal["either", "required", "optional"] = "either"
    contract: str = ""


class Filters(CommonFilters):
    focus: Focus = ""
    deleted: bool = False
    sort: Literal["newest", "oldest", "title", "company", "expiration"] = "newest"


def matching(uid: int, f: Filters) -> Select:
    stmt = (
        select(JobOffer)
        .join(Company, JobOffer.company_id == Company.id)
        .where(
            JobOffer.user_id == uid,
            JobOffer.deleted_at.is_not(None) if f.deleted else JobOffer.deleted_at.is_(None),
        )
    )
    if f.q:
        q = normalized_name(f.q).casefold()
        stmt = stmt.where(
            func.fold_name(JobOffer.title).contains(q, autoescape=True)
            | func.fold_name(Company.name).contains(q, autoescape=True)
        )
    if f.location:
        stmt = stmt.where(
            func.fold_name(JobOffer.location).contains(
                normalized_name(f.location).casefold(), autoescape=True
            )
        )
    if f.status:
        stmt = stmt.where(JobOffer.status == f.status)
    if f.availability:
        stmt = stmt.where(availability(utc_now().date()) == f.availability)
    if f.focus:
        now = utc_now()
        progress = milestones(uid, now)
        stmt = stmt.outerjoin(progress, progress.c.offer_id == JobOffer.id).where(
            indicators(progress, now)[f.focus]
        )
    for model, value in (
        (OfferCategory, f.category),
        (OfferSeniority, f.seniority),
        (OfferArrangement, f.arrangement),
    ):
        if value:
            stmt = stmt.where(
                JobOffer.id.in_(
                    select(model.offer_id).where(
                        func.fold_name(model.value) == normalized_name(value).casefold()
                    )
                )
            )
    if f.technology:
        tech = (
            select(OfferTechnology.offer_id)
            .join(Technology)
            .where(func.fold_name(Technology.name) == normalized_name(f.technology).casefold())
        )
        if f.technology_role != "either":
            tech = tech.where(OfferTechnology.required == (f.technology_role == "required"))
        stmt = stmt.where(JobOffer.id.in_(tech))
    if f.contract:
        stmt = stmt.where(
            JobOffer.id.in_(select(Contract.offer_id).where(Contract.kind == f.contract))
        )
    order = {
        "newest": JobOffer.id.desc(),
        "oldest": JobOffer.id,
        "title": func.fold_name(JobOffer.title),
        "company": func.fold_name(Company.name),
        "expiration": JobOffer.expiration_date.asc().nulls_last(),
    }
    return stmt.order_by(order[f.sort], JobOffer.id)


def selected(db: Session, uid: int, ids: list[int], deleted: bool) -> list[JobOffer]:
    if not ids or len(ids) != len(set(ids)):
        raise HTTPException(422, "Invalid selection")
    rows = list(db.scalars(matching(uid, Filters(deleted=deleted)).where(JobOffer.id.in_(ids))))
    if len(rows) != len(ids):
        raise HTTPException(404, "Offer not found")
    return rows


def suggestions(db: Session, uid: int) -> dict[str, list[str]]:
    result = {}
    for key, model in (("company", Company), ("technology", Technology)):
        result[key] = list(db.scalars(select(model.name).order_by(model.name)))
    for key, model, value in (
        ("location", JobOffer, JobOffer.location),
        ("category", OfferCategory, OfferCategory.value),
        ("seniority", OfferSeniority, OfferSeniority.value),
    ):
        query = select(value)
        if model is not JobOffer:
            query = query.join(JobOffer)
        result[key] = list(
            db.scalars(query.where(JobOffer.user_id == uid, value != "").distinct().order_by(value))
        )
    return result
