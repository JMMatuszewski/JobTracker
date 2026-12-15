from collections import Counter
from decimal import Decimal
from typing import Any

import pandas as pd

DIMENSIONS = (
    "required_technologies",
    "optional_technologies",
    "categories",
    "seniorities",
    "work_arrangements",
    "employment_types",
    "contract_types",
    "location",
    "company",
    "company_type",
    "source",
    "english",
    "experience_years",
    "status",
)


def labels(offer: dict, field: str) -> list[str]:
    value = offer.get(field)
    if field == "contract_types":
        value = [c["kind"] for c in offer["contracts"]]
    values = value if isinstance(value, list) else [value]
    unique = {}
    for v in values:
        if v is None or pd.isna(v):
            continue
        name = format(v.normalize(), "f") if isinstance(v, Decimal) else str(v).strip()
        if name:
            unique.setdefault(name.casefold(), name)
    return list(unique.values())


def market(offers: list[dict]) -> dict[str, Any]:
    counts = {}
    for field in DIMENSIONS:
        counter = Counter(label for o in offers for label in labels(o, field))
        counts[field] = dict(
            sorted(counter.items(), key=lambda item: (-item[1], item[0].casefold(), item[0]))
        )
    comparisons = {}
    if offers:
        fields = ("categories", "seniorities", "required_technologies", "optional_technologies")
        frame = pd.DataFrame([{"id": o["id"], **{k: labels(o, k) for k in fields}} for o in offers])
        for group in ("categories", "seniorities"):
            members = frame.explode(group).dropna(subset=[group])
            sizes = members.groupby(group).id.nunique()
            comparisons[group] = {}
            for role in ("required_technologies", "optional_technologies"):
                demand = members.explode(role).groupby([group, role]).id.nunique()
                groups = {name: {"total": int(n), "counts": {}} for name, n in sizes.items()}
                for (name, tech), n in demand.items():
                    groups[name]["counts"][tech] = int(n)
                comparisons[group][role] = groups
    return {"counts": counts, "comparisons": comparisons}
