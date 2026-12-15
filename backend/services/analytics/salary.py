"""Calculate midpoint statistics only within compatible units."""

from collections import defaultdict
from decimal import Decimal
from math import ceil, isfinite, sqrt

import numpy as np
import pandas as pd

from backend.services.analytics.market import labels
from backend.services.analytics.queries import analysis_date

UNITS = ("kind", "currency", "basis", "period")


def statistics(values: list[Decimal]) -> dict:
    if not values:
        return {"count": 0, "histogram": []}
    data = np.asarray(values, dtype=float)
    p10, q1, median, q3, p90 = np.percentile(data, [10, 25, 50, 75, 90], method="linear")
    bins = 1 if data.min() == data.max() else min(30, ceil(sqrt(len(data))))
    counts, edges = np.histogram(data, bins=bins)
    return {
        "count": len(values),
        "mean": float(sum(values) / len(values)),
        "median": float(median),
        "minimum": float(data.min()),
        "maximum": float(data.max()),
        "std": float(np.std(data, ddof=0)),
        "q1": float(q1),
        "q3": float(q3),
        "iqr": float(q3 - q1),
        "p10": float(p10),
        "p90": float(p90),
        "histogram": [
            {"left": float(edges[i]), "right": float(edges[i + 1]), "count": int(n)}
            for i, n in enumerate(counts)
        ],
    }


def comparisons(frame: pd.DataFrame, field: str) -> list[dict]:
    data = frame.explode(field) if field != "month" else frame
    summary = data.groupby(field, dropna=True)["midpoint"].agg(["count", "median", "mean"])
    return summary.rename_axis("group").reset_index().to_dict("records")


def money(value) -> Decimal | None:
    if value is None or pd.isna(value):
        return None
    d = Decimal(str(value))
    return d if d.is_finite() else None


def salary_summary(
    offers: list[dict], progress: dict | None = None, basis: str = "publication"
) -> list[dict]:
    groups = defaultdict(list)
    progress = progress or {}
    for offer in offers:
        for contract in offer["contracts"]:
            groups[tuple(contract[key] for key in UNITS)].append((offer, contract))
    summaries = []
    for unit, items in sorted(groups.items()):
        minimum_only = maximum_only = 0
        points = []
        values = []
        for offer, contract in items:
            low, high = money(contract["minimum"]), money(contract["maximum"])
            if low is None or high is None:
                minimum_only += int(low is not None)
                maximum_only += int(high is not None)
                continue
            midpoint = (low + high) / 2
            values.append(midpoint)
            oid = offer["id"]
            when = analysis_date(offer, progress.get(oid, {}), basis)
            years = offer.get("experience_years")
            points.append(
                {
                    "id": oid,
                    "title": offer["title"],
                    "company": offer["company"],
                    "midpoint": float(midpoint),
                    "experience": float(years) if pd.notna(years) and isfinite(years) else None,
                    "month": when.strftime("%Y-%m") if pd.notna(when) else None,
                    "categories": labels(offer, "categories"),
                    "seniorities": labels(offer, "seniorities"),
                }
            )
        frame = pd.DataFrame(points)
        comparable = len(values) + minimum_only + maximum_only
        summaries.append(
            dict(zip(UNITS, unit, strict=True))
            | statistics(values)
            | {
                "matching": len(offers),
                "comparable": comparable,
                "minimum_only": minimum_only,
                "maximum_only": maximum_only,
                "missing": len(offers) - comparable,
                "missing_experience": sum(p["experience"] is None for p in points),
                "missing_date": sum(p["month"] is None for p in points),
                "points": points,
                "comparisons": {
                    key: comparisons(frame, key) if points else []
                    for key in ("categories", "seniorities", "month")
                },
            }
        )
    return summaries
