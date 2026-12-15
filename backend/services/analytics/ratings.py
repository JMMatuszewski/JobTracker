from collections import Counter

import pandas as pd

from backend.services.analytics.recruitment import by_dimension


def ratings(offers: list[dict], results: pd.DataFrame) -> dict:
    keys = ("attractiveness", "chance")
    distributions = {}
    excluded = {}
    for key in keys:
        counts = Counter(o[key] for o in offers if pd.notna(o.get(key)) and o[key] in range(1, 6))
        distributions[key] = [{"rating": i, "count": counts[i]} for i in range(1, 6)]
        excluded[key] = len(offers) - sum(counts.values())
    pairs = Counter(
        (o["attractiveness"], o["chance"])
        for o in offers
        if all(pd.notna(o.get(k)) and o[k] in range(1, 6) for k in keys)
    )
    excluded["pair"] = len(offers) - sum(pairs.values())
    return {
        "distribution": distributions,
        "excluded": excluded,
        "pairs": [
            {"attractiveness": a, "chance": c, "count": pairs[a, c]}
            for a in range(1, 6)
            for c in range(1, 6)
        ],
        "groups": {k: by_dimension(offers, results, k) for k in keys},
    }
