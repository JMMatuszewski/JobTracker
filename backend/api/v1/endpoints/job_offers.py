from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from sqlalchemy import delete, select
from sqlalchemy.exc import IntegrityError

from backend.api.dependencies import DatabaseSession
from backend.api.v1.endpoints.auth import Admin, CurrentUser, commit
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
from backend.schemas.tracking import OfferInput, Status
from backend.services.attachments import cleanup, offer_files
from backend.utils.datetime import utc_now

router = APIRouter(tags=["Job offers"])
GROUPS = {
    "categories": OfferCategory,
    "seniorities": OfferSeniority,
    "work_arrangements": OfferArrangement,
    "employment_types": OfferEmployment,
}


def columns(obj):
    return {c.key: getattr(obj, c.key) for c in obj.__table__.columns}


def owned(db, user, oid):
    obj = db.get(JobOffer, oid)
    if not obj or obj.user_id != user.id:
        raise HTTPException(404, "Offer not found")
    return obj


def dictionary(db, model, name):
    name = name.strip()
    if not name:
        raise HTTPException(422, "Empty dictionary value")
    obj = db.scalar(select(model).where(model.name == name))
    if not obj:
        obj = model(name=name)
        db.add(obj)
        db.flush()
    return obj.id


def serialize(db, obj):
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


def save(db, user, data, obj=None):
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
    try:
        db.flush()
    except IntegrityError as exc:
        db.rollback()
        if getattr(exc.orig, "sqlite_errorname", None) != "SQLITE_CONSTRAINT_UNIQUE":
            raise
        raise HTTPException(409, "Duplicate offer URL") from None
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
    commit(db)
    return serialize(db, obj)


@router.get("/job-offers")
def offers(
    user: CurrentUser,
    db: DatabaseSession,
    q: str = "",
    deleted: bool = False,
    offset: int = 0,
    limit: int = 100,
    status: str = "",
    availability: str = "",
):
    stmt = select(JobOffer).where(
        JobOffer.user_id == user.id,
        JobOffer.deleted_at.is_not(None) if deleted else JobOffer.deleted_at.is_(None),
    )
    if q:
        stmt = stmt.join(Company, JobOffer.company_id == Company.id).where(
            JobOffer.title.contains(q, autoescape=True) | Company.name.contains(q, autoescape=True)
        )
    if status:
        stmt = stmt.where(JobOffer.status == status)
    rows = [serialize(db, obj) for obj in db.scalars(stmt.order_by(JobOffer.id.desc()))]
    if availability:
        rows = [item for item in rows if item["availability"] == availability]
    offset = max(0, offset)
    return rows[offset : offset + min(1000, max(1, limit))]


@router.post("/job-offers", status_code=201)
def create(data: OfferInput, user: CurrentUser, db: DatabaseSession):
    return save(db, user, data)


@router.get("/job-offers/{oid}")
def get(oid: int, user: CurrentUser, db: DatabaseSession):
    return serialize(db, owned(db, user, oid))


@router.put("/job-offers/{oid}")
def edit(oid: int, data: OfferInput, user: CurrentUser, db: DatabaseSession):
    return save(db, user, data, owned(db, user, oid))


@router.delete("/job-offers/{oid}")
def remove(oid: int, user: CurrentUser, db: DatabaseSession, permanent: bool = False):
    obj = owned(db, user, oid)
    keys = offer_files(db, oid) if permanent else []
    if permanent:
        if not obj.deleted_at:
            raise HTTPException(409, "Soft delete first")
        db.delete(obj)
    else:
        obj.deleted_at = utc_now()
    db.commit()
    cleanup(keys)
    return {"ok": True}


@router.post("/job-offers/{oid}/restore")
def restore(oid: int, user: CurrentUser, db: DatabaseSession):
    obj = owned(db, user, oid)
    obj.deleted_at = None
    db.commit()
    return serialize(db, obj)


class StatusInput(BaseModel):
    status: Status
    notes: str = ""


@router.patch("/job-offers/{oid}/status")
def status_change(oid: int, data: StatusInput, user: CurrentUser, db: DatabaseSession):
    obj = owned(db, user, oid)
    if obj.status != data.status:
        obj.status = data.status
        db.add(StatusHistory(offer_id=oid, status=data.status, notes=data.notes))
        db.commit()
    return serialize(db, obj)


@router.get("/job-offers/{oid}/history")
def history(oid: int, user: CurrentUser, db: DatabaseSession):
    owned(db, user, oid)
    return [
        columns(h)
        for h in db.scalars(
            select(StatusHistory).where(StatusHistory.offer_id == oid).order_by(StatusHistory.id)
        )
    ]


@router.get("/companies")
def companies(user: CurrentUser, db: DatabaseSession):
    return [columns(c) for c in db.scalars(select(Company).order_by(Company.name))]


@router.get("/technologies")
def technologies(user: CurrentUser, db: DatabaseSession):
    return [columns(c) for c in db.scalars(select(Technology).order_by(Technology.name))]


@router.post("/admin/technologies")
def add_technology(name: str, user: Admin, db: DatabaseSession):
    tid = dictionary(db, Technology, name)
    commit(db)
    return {"id": tid}
