from typing import Annotated, Any

from fastapi import APIRouter, Depends
from pydantic import BaseModel, ConfigDict

from backend.api.dependencies import DatabaseSession
from backend.api.v1.endpoints.auth import CurrentUser
from backend.services.analytics.dashboard import dashboard
from backend.services.analytics.market import market
from backend.services.analytics.queries import AnalyticsFilters, load_sample
from backend.services.analytics.ratings import ratings
from backend.services.analytics.recruitment import outcomes, recruitment
from backend.services.analytics.salary import salary_summary
from backend.utils.datetime import utc_now

router = APIRouter(tags=["Analytics"])


class AnalyticsResponse(BaseModel):
    model_config = ConfigDict(allow_inf_nan=False)
    total: int
    active: int
    applied: int
    upcoming: int
    date_basis: str
    counts: dict[str, dict[str, int]]
    comparisons: dict[str, Any]
    salary_summary: list[dict]
    funnel: dict[str, int]
    recruitment: dict[str, Any]
    ratings: dict[str, Any]
    offers: list[dict]
    attention: dict[str, list[int]]


@router.get("/analytics/dashboard")
def indicators(user: CurrentUser, db: DatabaseSession):
    return dashboard(db, user.id, utc_now())


@router.get("/analytics")
def analytics(
    user: CurrentUser,
    db: DatabaseSession,
    filters: Annotated[AnalyticsFilters, Depends()],
    include_offers: bool = True,
) -> AnalyticsResponse:
    sample = load_sample(db, user.id, filters, utc_now())
    results = outcomes(sample)
    performance = recruitment(sample, results)
    funnel = performance.pop("funnel")
    return AnalyticsResponse(
        total=len(sample.offers),
        active=sum(o["availability"] == "Active" for o in sample.offers),
        applied=funnel["Applied"],
        upcoming=sample.upcoming,
        date_basis=sample.basis,
        **market(sample.offers),
        salary_summary=salary_summary(sample.offers, sample.progress, sample.basis),
        funnel=funnel,
        recruitment=performance,
        ratings=ratings(sample.offers, results),
        offers=sample.offers if include_offers else [],
        attention=sample.attention,
    )
