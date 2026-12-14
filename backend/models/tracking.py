from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import JSON, ForeignKey, Numeric, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from backend.db.base import Base
from backend.db.types import UTCDateTime
from backend.utils.datetime import utc_now


class Company(Base):
    __tablename__ = "companies"
    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(200, collation="NOCASE"), unique=True)


class Technology(Base):
    __tablename__ = "technologies"
    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(100, collation="NOCASE"), unique=True)


class JobOffer(Base):
    __tablename__ = "job_offers"
    __table_args__ = (UniqueConstraint("user_id", "url"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    company_id: Mapped[int] = mapped_column(ForeignKey("companies.id"))
    client_company_id: Mapped[int | None] = mapped_column(ForeignKey("companies.id"))
    title: Mapped[str] = mapped_column(String(200))
    url: Mapped[str] = mapped_column(Text)
    company_type: Mapped[str] = mapped_column(String(40))
    location: Mapped[str] = mapped_column(String(200))
    address: Mapped[str] = mapped_column(Text)
    description: Mapped[str] = mapped_column(Text)
    source: Mapped[str] = mapped_column(String(100))
    publication_date: Mapped[date | None]
    expiration_date: Mapped[date | None]
    english: Mapped[str | None] = mapped_column(String(2))
    experience_years: Mapped[Decimal | None] = mapped_column(Numeric(5, 2))
    recruitment_mode: Mapped[str] = mapped_column(String(30))
    attractiveness: Mapped[int | None]
    chance: Mapped[int | None]
    notes: Mapped[str] = mapped_column(Text)
    availability: Mapped[str] = mapped_column(String(30))
    status: Mapped[str] = mapped_column(String(40))
    created_at: Mapped[datetime] = mapped_column(UTCDateTime(), default=utc_now)
    updated_at: Mapped[datetime] = mapped_column(UTCDateTime(), default=utc_now, onupdate=utc_now)
    deleted_at: Mapped[datetime | None] = mapped_column(UTCDateTime())


class Contract(Base):
    __tablename__ = "job_offer_contracts"
    __table_args__ = (UniqueConstraint("offer_id", "kind"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    offer_id: Mapped[int] = mapped_column(
        ForeignKey("job_offers.id", ondelete="CASCADE"), index=True
    )
    kind: Mapped[str] = mapped_column(String(20))
    minimum: Mapped[Decimal | None] = mapped_column(Numeric(14, 2))
    maximum: Mapped[Decimal | None] = mapped_column(Numeric(14, 2))
    currency: Mapped[str] = mapped_column(String(3))
    basis: Mapped[str] = mapped_column(String(20))
    period: Mapped[str] = mapped_column(String(20))


class OfferTechnology(Base):
    __tablename__ = "job_offer_technologies"
    offer_id: Mapped[int] = mapped_column(
        ForeignKey("job_offers.id", ondelete="CASCADE"), primary_key=True
    )
    technology_id: Mapped[int] = mapped_column(ForeignKey("technologies.id"), primary_key=True)
    required: Mapped[bool]


class OfferCategory(Base):
    __tablename__ = "job_offer_categories"
    offer_id: Mapped[int] = mapped_column(
        ForeignKey("job_offers.id", ondelete="CASCADE"), primary_key=True
    )
    value: Mapped[str] = mapped_column(String(100), primary_key=True)


class OfferSeniority(Base):
    __tablename__ = "job_offer_seniorities"
    offer_id: Mapped[int] = mapped_column(
        ForeignKey("job_offers.id", ondelete="CASCADE"), primary_key=True
    )
    value: Mapped[str] = mapped_column(String(100), primary_key=True)


class OfferArrangement(Base):
    __tablename__ = "job_offer_work_arrangements"
    offer_id: Mapped[int] = mapped_column(
        ForeignKey("job_offers.id", ondelete="CASCADE"), primary_key=True
    )
    value: Mapped[str] = mapped_column(String(100), primary_key=True)


class OfferEmployment(Base):
    __tablename__ = "job_offer_employment_types"
    offer_id: Mapped[int] = mapped_column(
        ForeignKey("job_offers.id", ondelete="CASCADE"), primary_key=True
    )
    value: Mapped[str] = mapped_column(String(100), primary_key=True)


class StatusHistory(Base):
    __tablename__ = "application_status_history"
    id: Mapped[int] = mapped_column(primary_key=True)
    offer_id: Mapped[int] = mapped_column(
        ForeignKey("job_offers.id", ondelete="CASCADE"), index=True
    )
    status: Mapped[str] = mapped_column(String(40))
    notes: Mapped[str] = mapped_column(Text, default="")
    created_at: Mapped[datetime] = mapped_column(UTCDateTime(), default=utc_now)


class RecruitmentEvent(Base):
    __tablename__ = "recruitment_events"
    id: Mapped[int] = mapped_column(primary_key=True)
    offer_id: Mapped[int] = mapped_column(
        ForeignKey("job_offers.id", ondelete="CASCADE"), index=True
    )
    title: Mapped[str] = mapped_column(String(200))
    kind: Mapped[str] = mapped_column(String(40))
    status: Mapped[str] = mapped_column(String(40))
    start: Mapped[datetime] = mapped_column(UTCDateTime())
    end: Mapped[datetime] = mapped_column(UTCDateTime())
    mode: Mapped[str] = mapped_column(String(30))
    meeting_url: Mapped[str] = mapped_column(Text)
    address: Mapped[str] = mapped_column(Text)
    contact_person: Mapped[str] = mapped_column(String(200))
    email: Mapped[str] = mapped_column(String(254))
    phone: Mapped[str] = mapped_column(String(45))
    preparation: Mapped[str] = mapped_column(Text)
    feedback: Mapped[str] = mapped_column(Text)


class EventHistory(Base):
    __tablename__ = "recruitment_event_history"
    id: Mapped[int] = mapped_column(primary_key=True)
    event_id: Mapped[int] = mapped_column(
        ForeignKey("recruitment_events.id", ondelete="CASCADE"), index=True
    )
    snapshot: Mapped[dict] = mapped_column(JSON)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime(), default=utc_now)


class EventAttachment(Base):
    __tablename__ = "recruitment_event_attachments"
    id: Mapped[int] = mapped_column(primary_key=True)
    event_id: Mapped[int] = mapped_column(
        ForeignKey("recruitment_events.id", ondelete="CASCADE"), index=True
    )
    filename: Mapped[str] = mapped_column(String(255))
    storage_key: Mapped[str] = mapped_column(String(64), unique=True)
