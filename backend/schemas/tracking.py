from datetime import date
from decimal import Decimal
from typing import Literal

from pydantic import AwareDatetime, BaseModel, EmailStr, Field, HttpUrl, model_validator

from backend.utils.names import normalized_name

Availability = Literal["Active", "Expired", "Withdrawn", "Unknown"]


Status = Literal[
    "Saved",
    "Applied",
    "HR Interview",
    "Technical Interview",
    "Recruitment Task",
    "Awaiting Decision",
    "Offer Received",
    "Accepted",
    "Rejected",
    "Withdrawn",
    "Not Interested",
]


class ContractInput(BaseModel):
    kind: Literal["B2B", "UoP", "UZ", "UoD", "Other"]
    minimum: Decimal | None = Field(None, ge=0, max_digits=14, decimal_places=2)
    maximum: Decimal | None = Field(None, ge=0, max_digits=14, decimal_places=2)
    currency: Literal["PLN", "EUR", "USD", "GBP"] = "PLN"
    basis: Literal["net", "gross", "net+VAT"] = "gross"
    period: Literal["hourly", "daily", "monthly", "annual"] = "monthly"

    @model_validator(mode="after")
    def bounds(self):
        if self.minimum is not None and self.maximum is not None and self.minimum > self.maximum:
            raise ValueError("Minimum exceeds maximum")
        return self


class OfferInput(BaseModel):
    title: str = Field(min_length=1, max_length=200)
    company: str = Field(min_length=1, max_length=200)
    client_company: str | None = Field(None, max_length=200)
    url: HttpUrl
    company_type: Literal["direct employer", "recruitment agency", "outsourcing", "unknown"] = (
        "unknown"
    )
    location: str = ""
    address: str = ""
    description: str = ""
    source: str = ""
    publication_date: date | None = None
    expiration_date: date | None = None
    english: Literal["A1", "A2", "B1", "B2", "C1", "C2"] | None = None
    experience_years: Decimal | None = Field(None, ge=0, max_digits=5, decimal_places=2)
    recruitment_mode: Literal["online", "on-site", "mixed", "unknown"] = "unknown"
    attractiveness: int | None = Field(None, ge=1, le=5)
    chance: int | None = Field(None, ge=1, le=5)
    notes: str = ""
    availability: Availability = "Unknown"
    status: Status = "Saved"
    categories: list[str] = Field(default_factory=list)
    seniorities: list[str] = Field(default_factory=list)
    work_arrangements: list[Literal["on-site", "hybrid", "remote"]] = Field(default_factory=list)
    employment_types: list[Literal["full-time", "part-time"]] = Field(default_factory=list)
    required_technologies: list[str] = Field(default_factory=list)
    optional_technologies: list[str] = Field(default_factory=list)
    contracts: list[ContractInput] = Field(default_factory=list)

    @model_validator(mode="after")
    def consistency(self):
        self.title = self.title.strip()
        self.company = normalized_name(self.company)
        self.client_company = normalized_name(self.client_company or "") or None
        for key in ("required_technologies", "optional_technologies", "categories", "seniorities"):
            unique = {}
            for name in getattr(self, key):
                name = normalized_name(name) if "technologies" in key else name.strip()
                if not name:
                    raise ValueError("Empty list item")
                unique.setdefault(name.casefold(), name)
            setattr(self, key, list(unique.values()))
        if not self.title or not self.company:
            raise ValueError("Title and company required")
        if (
            self.client_company
            and self.client_company.strip().casefold() == self.company.casefold()
        ):
            raise ValueError("Client must differ from company")
        if (
            self.publication_date
            and self.expiration_date
            and self.publication_date > self.expiration_date
        ):
            raise ValueError("Invalid dates")
        if len({c.kind for c in self.contracts}) != len(self.contracts):
            raise ValueError("Duplicate contract")
        if {s.strip().casefold() for s in self.required_technologies} & {
            s.strip().casefold() for s in self.optional_technologies
        }:
            raise ValueError("Technology overlap")
        return self


class EventTimes(BaseModel):
    start: AwareDatetime
    end: AwareDatetime

    @model_validator(mode="after")
    def dates(self):
        if self.end < self.start:
            raise ValueError("End precedes start")
        return self


class EventInput(EventTimes):
    offer_id: int
    title: str = Field(min_length=1, max_length=200)
    kind: Literal["HR", "technical", "live coding", "task", "manager", "follow-up", "other"] = (
        "other"
    )
    status: Literal[
        "scheduled", "in progress", "completed", "rescheduled", "cancelled", "missed"
    ] = "scheduled"
    mode: Literal["online", "on-site", "mixed", "unknown"] = "unknown"
    meeting_url: HttpUrl | None = None
    address: str = ""
    contact_person: str = ""
    email: EmailStr | None = None
    phone: str = ""
    preparation: str = ""
    feedback: str = ""
