from collections import Counter
from typing import get_args

import numpy as np
import pandas as pd

from backend.schemas.tracking import Status
from backend.services.analytics.market import labels
from backend.services.analytics.queries import Sample

OUTCOMES = ("interview", "offer", "acceptance", "rejection", "withdrawal")


def percentage(n: int, total: int) -> float | None:
    return round(100 * n / total, 2) if total else None


def outcomes(sample: Sample) -> pd.DataFrame:
    return pd.DataFrame(
        [
            {
                "id": o["id"],
                "applied": int(sample.progress[o["id"]]["applied"] is not None),
                **{key: int(sample.progress[o["id"]][key] is not None) for key in OUTCOMES},
            }
            for o in sample.offers
        ],
        columns=["id", "applied", *OUTCOMES],
    )


def by_dimension(offers: list[dict], results: pd.DataFrame, field: str) -> list[dict]:
    if not offers:
        return []
    groups = (
        pd.DataFrame([{"id": o["id"], "group": labels(o, field)} for o in offers])
        .explode("group")
        .dropna()
    )
    if groups.empty:
        return []
    totals = groups.merge(results, on="id", validate="many_to_one").groupby("group")
    summary = totals[["applied", *OUTCOMES]].sum()
    summary["offers"] = totals.size()
    rows = summary.reset_index().to_dict("records")
    for row in rows:
        for key in OUTCOMES:
            row[key + "_pct"] = percentage(row[key], row["applied"])
    return rows


def recruitment(sample: Sample, results: pd.DataFrame) -> dict:
    funnel = {
        status: sum(status in stages for stages in sample.stages.values())
        for status in get_args(Status)
    }
    applications = [m for m in sample.progress.values() if m["applied"] is not None]
    n = len(applications)
    conversions = [
        {
            "outcome": key,
            "count": int(results[key].sum()),
            "applications": n,
            "percent": percentage(int(results[key].sum()), n),
        }
        for key in OUTCOMES
    ]
    durations = []
    for key in ("response", "interview", "terminal"):
        days = [
            (m[key] - m["applied"]).total_seconds() / 86400
            for m in applications
            if m[key] and m[key] > m["applied"]
        ]
        durations.append(
            {
                "milestone": key,
                "eligible": len(days),
                "excluded": n - len(days),
                "mean_days": float(np.mean(days)) if days else None,
                "median_days": float(np.median(days)) if days else None,
            }
        )
    months = Counter(m["applied"].strftime("%Y-%m") for m in applications)
    return {
        "funnel": funnel,
        "conversions": conversions,
        "durations": durations,
        "activity": [{"month": month, "count": months[month]} for month in sorted(months)],
        "groups": {
            k: by_dimension(sample.offers, results, k)
            for k in ("categories", "seniorities", "company", "source")
        },
    }
