from typing import Any

from fastapi import HTTPException
from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session

from backend.models.tracking import (
    Company,
    Contract,
    JobOffer,
    OfferArrangement,
    OfferCategory,
    OfferEmployment,
    OfferSeniority,
    OfferTechnology,
    StatusHistory,
    Technology,
)
from backend.models.user import User
from backend.schemas.tracking import OfferInput
from backend.utils.datetime import utc_now
from backend.utils.names import normalized_name

GROUPS = {
    "categories": OfferCategory,
    "seniorities": OfferSeniority,
    "work_arrangements": OfferArrangement,
    "employment_types": OfferEmployment,
}


def columns(obj: Any) -> dict[str, Any]:
    return {c.key: getattr(obj, c.key) for c in obj.__table__.columns}


def owned(db: Session, user: User, oid: int) -> JobOffer:
    obj = db.get(JobOffer, oid)
    if not obj or obj.user_id != user.id:
        raise HTTPException(404, "Offer not found")
    return obj


def dictionary(db: Session, model: type[Company] | type[Technology], name: str) -> int:
    name = normalized_name(name)
    if not name:
        raise HTTPException(422, "Empty dictionary value")
    obj = db.scalar(select(model).where(func.fold_name(model.name) == name.casefold()))
    if not obj:
        obj = model(name=name)
        db.add(obj)
        db.flush()
    return obj.id


def serialize(db: Session, obj: JobOffer) -> dict[str, Any]:
    out = columns(obj)
    out["company"] = db.get(Company, obj.company_id).name
    out["client_company"] = (
        db.get(Company, obj.client_company_id).name if obj.client_company_id else None
    )
    if (
        obj.expiration_date
        and obj.expiration_date < utc_now().date()
        and obj.availability != "Withdrawn"
    ):
        out["availability"] = "Expired"
    for key, model in GROUPS.items():
        out[key] = list(db.scalars(select(model.value).where(model.offer_id == obj.id)))
    out["contracts"] = [
        columns(c) for c in db.scalars(select(Contract).where(Contract.offer_id == obj.id))
    ]
    for required, key in [(True, "required_technologies"), (False, "optional_technologies")]:
        out[key] = list(
            db.scalars(
                select(Technology.name)
                .join(OfferTechnology)
                .where(OfferTechnology.offer_id == obj.id, OfferTechnology.required == required)
            )
        )
    return out


def persist(db: Session, user: User, data: OfferInput, obj: JobOffer | None = None) -> JobOffer:
    old = obj.status if obj else None
    values = data.model_dump(
        exclude=set(GROUPS)
        | {
            "company",
            "client_company",
            "contracts",
            "required_technologies",
            "optional_technologies",
            "url",
        }
    )
    values.update(
        url=str(data.url),
        company_id=dictionary(db, Company, data.company),
        client_company_id=dictionary(db, Company, data.client_company)
        if data.client_company
        else None,
    )
    if obj is None:
        obj = JobOffer(user_id=user.id, **values)
        db.add(obj)
    else:
        for k, v in values.items():
            setattr(obj, k, v)
    db.flush()
    for key, model in GROUPS.items():
        db.execute(delete(model).where(model.offer_id == obj.id))
        db.add_all([model(offer_id=obj.id, value=v) for v in set(getattr(data, key))])
    db.execute(delete(Contract).where(Contract.offer_id == obj.id))
    db.add_all([Contract(offer_id=obj.id, **c.model_dump()) for c in data.contracts])
    db.execute(delete(OfferTechnology).where(OfferTechnology.offer_id == obj.id))
    for required, names in [
        (True, data.required_technologies),
        (False, data.optional_technologies),
    ]:
        ids = {dictionary(db, Technology, n) for n in names}
        db.add_all(
            [OfferTechnology(offer_id=obj.id, technology_id=i, required=required) for i in ids]
        )
    if old != obj.status:
        db.add(StatusHistory(offer_id=obj.id, status=obj.status))
    db.flush()
    return obj


def begin_batch(db: Session) -> None:
    # Under sqlite3 legacy transaction control a SELECT does not acquire a
    # transaction and a standalone SAVEPOINT can commit on release. Lock before
    # checking ownership, deletion state or URL conflicts for a write batch.
    connection = db.connection()
    if not connection.connection.driver_connection.in_transaction:
        connection.exec_driver_sql("BEGIN IMMEDIATE")
