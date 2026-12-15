"""Explicit, offline reset of synthetic testing records only."""

from datetime import UTC, datetime, timedelta
from pathlib import Path

from sqlalchemy import delete
from sqlalchemy.orm import Session

from backend.core.config import PROJECT_ROOT, Environment, get_settings
from backend.db.base import Base
from backend.models import User
from backend.models.tracking import (
    Company,
    Contract,
    JobOffer,
    OfferArrangement,
    OfferCategory,
    OfferEmployment,
    OfferSeniority,
    OfferTechnology,
    RecruitmentEvent,
    StatusHistory,
    Technology,
)

PASSWORD = "JobTracker-test-2026!"
ANCHOR = datetime(2026, 1, 15, 12, tzinfo=UTC)


def require_testing() -> Path:
    settings = get_settings()
    expected = PROJECT_ROOT / "data" / "databases" / "testing.db"
    if settings.environment != Environment.TESTING or settings.database_path != expected:
        raise RuntimeError("Reset requires the testing environment")
    if (
        expected.resolve() != expected.absolute()
        or expected.stat().st_nlink != 1
        or not expected.is_file()
    ):
        raise RuntimeError("Testing database must exist and must not be a symlink")
    return expected


def reset_and_seed(db: Session, anchor: datetime = ANCHOR) -> None:
    expected = require_testing()
    if Path(db.get_bind().url.database).resolve() != expected.resolve():
        raise RuntimeError("Unexpected database binding")
    if anchor.tzinfo is None or anchor.utcoffset() is None:
        raise ValueError("Anchor must be timezone aware")
    from pwdlib import PasswordHash

    password_hash = PasswordHash.recommended().hash(PASSWORD)
    for table in reversed(Base.metadata.sorted_tables):
        db.execute(delete(table))
    for uid, name, active, admin in [
        (1, "tester", True, False),
        (2, "other", True, False),
        (3, "admin", True, True),
        (4, "inactive", False, False),
    ]:
        db.add(
            User(
                id=uid,
                username=name,
                email=f"{name}@example.com",
                password_hash=password_hash,
                is_active=active,
                is_admin=admin,
                created_at=anchor,
                updated_at=anchor,
            )
        )
    db.add_all(
        [
            Company(id=1, name="Example Software"),
            Company(id=2, name="Example Data"),
            Company(id=3, name="Example Recruiting"),
        ]
    )
    db.add_all(
        [
            Technology(id=i, name=name)
            for i, name in enumerate(["Python", "pytest", "Playwright", "SQL", "FastAPI"], 1)
        ]
    )
    db.flush()
    rows = [
        (101, 1, 1, "Python Developer", "Saved", "Active", 30, False),
        (102, 1, 1, "Automation Tester", "Applied", "Active", 10, False),
        (103, 1, 2, "Data Engineer", "Technical Interview", "Active", 2, False),
        (104, 1, 2, "Data Analyst", "Rejected", "Expired", -2, False),
        (105, 1, 3, "Backend Developer", "Accepted", "Withdrawn", None, False),
        (106, 1, 1, "Deleted Python Offer", "Saved", "Unknown", None, True),
        (201, 2, 2, "Private Other Offer", "Saved", "Active", 30, False),
    ]
    for oid, uid, cid, title, status, availability, expiry, deleted in rows:
        db.add(
            JobOffer(
                id=oid,
                user_id=uid,
                company_id=cid,
                title=title,
                url=f"https://example.com/jobs/{oid}",
                company_type="direct employer",
                location="Gdynia",
                address="",
                description="Synthetic offer",
                source="Seed",
                publication_date=(anchor - timedelta(days=20)).date(),
                expiration_date=(anchor + timedelta(days=expiry)).date()
                if expiry is not None
                else None,
                english="B2",
                experience_years=2,
                recruitment_mode="online",
                attractiveness=4,
                chance=3,
                notes="Synthetic data",
                availability=availability,
                status=status,
                created_at=anchor - timedelta(days=10),
                updated_at=anchor,
                deleted_at=anchor if deleted else None,
            )
        )
    db.flush()
    for oid, _, _, _, status, _, _, _ in rows:
        db.add_all(
            [
                OfferCategory(offer_id=oid, value="Testing" if oid == 102 else "Development"),
                OfferSeniority(offer_id=oid, value="Mid"),
                OfferArrangement(offer_id=oid, value="remote"),
                OfferEmployment(offer_id=oid, value="full-time"),
                OfferTechnology(offer_id=oid, technology_id=1, required=True),
                OfferTechnology(offer_id=oid, technology_id=2, required=False),
            ]
        )
        db.add(
            StatusHistory(
                id=oid * 10, offer_id=oid, status="Saved", created_at=anchor - timedelta(days=10)
            )
        )
        if status != "Saved":
            db.add(
                StatusHistory(
                    id=oid * 10 + 1,
                    offer_id=oid,
                    status=status,
                    created_at=anchor - timedelta(days=1),
                )
            )
    db.add_all(
        [
            Contract(
                id=1,
                offer_id=101,
                kind="B2B",
                minimum=75,
                maximum=100,
                currency="PLN",
                basis="net+VAT",
                period="hourly",
            ),
            Contract(
                id=2,
                offer_id=101,
                kind="UoP",
                minimum=9000,
                maximum=12000,
                currency="PLN",
                basis="gross",
                period="monthly",
            ),
            Contract(
                id=3,
                offer_id=102,
                kind="UoP",
                minimum=11000,
                maximum=13000,
                currency="PLN",
                basis="gross",
                period="monthly",
            ),
            Contract(
                id=4,
                offer_id=103,
                kind="B2B",
                minimum=90,
                maximum=None,
                currency="PLN",
                basis="net+VAT",
                period="hourly",
            ),
        ]
    )
    for eid, oid, kind, status, offset in [
        (301, 102, "HR", "completed", -2),
        (302, 103, "technical", "scheduled", 1),
        (303, 104, "HR", "cancelled", -1),
        (304, 201, "HR", "scheduled", 2),
    ]:
        start = anchor + timedelta(days=offset)
        db.add(
            RecruitmentEvent(
                id=eid,
                offer_id=oid,
                title=f"{kind} interview",
                kind=kind,
                status=status,
                start=start,
                end=start + timedelta(hours=1),
                mode="online",
                meeting_url="https://example.com/meeting",
                address="",
                contact_person="Example Recruiter",
                email="",
                phone="",
                preparation="Review Python",
                feedback="",
            )
        )
    db.flush()


def seed_analytics(db: Session, anchor: datetime = ANCHOR) -> None:
    """Optional extension of the testing seed in the caller's transaction."""
    expected = require_testing()
    if Path(db.get_bind().url.database).resolve() != expected.resolve():
        raise RuntimeError("Unexpected database binding")
    if anchor.tzinfo is None or anchor.utcoffset() is None:
        raise ValueError("Anchor must be timezone aware")

    # Days before the anchor, in chronological order.
    journeys = [
        [
            (100, "Applied"),
            (98, "HR Interview"),
            (95, "Technical Interview"),
            (90, "Offer Received"),
            (87, "Accepted"),
        ],
        [(66, "Applied"), (65, "Saved"), (64, "Applied"), (62, "HR Interview"), (59, "Rejected")],
        [(25, "Applied"), (18, "Withdrawn")],
        [(16, "Applied")],
        [(10, "Accepted")],
        [(8, "Saved")],
        [(6, "Applied"), (4, "Technical Interview"), (2, "Offer Received")],
    ]
    for index, journey in enumerate(journeys):
        oid = 701 + index
        created = anchor - timedelta(days=journey[0][0] + 2)
        db.add(
            JobOffer(
                id=oid,
                user_id=1,
                company_id=1 + index % 2,
                title=f"Analytics example {oid}",
                url=f"https://example.com/analytics/{oid}",
                location="Sample City",
                company_type="direct employer",
                address="",
                description="",
                notes="",
                source="Analytics profile",
                publication_date=created.date() if index != 5 else None,
                expiration_date=(anchor + timedelta(days=2)).date() if index == 5 else None,
                english="C1" if index % 2 else None,
                experience_years=None if index == 2 else index,
                recruitment_mode="online",
                attractiveness=[5, 3, 2, None, 1, 5, 4][index],
                chance=[4, 3, 1, 2, None, 5, 4][index],
                availability="Active",
                status=journey[-1][1],
                created_at=created,
                updated_at=anchor - timedelta(days=journey[-1][0]),
            )
        )
        db.flush()
        db.add_all(
            StatusHistory(offer_id=oid, status=status, created_at=anchor - timedelta(days=days))
            for days, status in journey
        )
        db.add_all(
            [
                OfferCategory(offer_id=oid, value="Development" if index % 2 else "Testing"),
                OfferSeniority(offer_id=oid, value="Senior" if index % 2 else "Junior"),
                OfferArrangement(offer_id=oid, value="hybrid"),
                OfferEmployment(offer_id=oid, value="part-time"),
                OfferTechnology(offer_id=oid, technology_id=3 if index % 2 else 4, required=True),
                OfferTechnology(offer_id=oid, technology_id=5, required=False),
            ]
        )
        if index == 0:
            db.add(OfferCategory(offer_id=oid, value="Development"))
        if index < 6:
            db.add(
                Contract(
                    offer_id=oid,
                    kind="B2B",
                    currency="EUR",
                    basis="net",
                    period="hourly",
                    minimum=None if index == 5 else 90 + 20 * index,
                    maximum=None if index == 4 else 110 + 20 * index,
                )
            )
        if index == 0:
            db.add(
                Contract(
                    offer_id=oid,
                    kind="UoP",
                    currency="EUR",
                    basis="gross",
                    period="monthly",
                    minimum=4000,
                    maximum=5000,
                )
            )
    db.flush()
