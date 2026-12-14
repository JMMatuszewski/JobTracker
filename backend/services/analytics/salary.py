"""Salary summaries without mixing incompatible compensation units."""

from collections import defaultdict

import numpy as np
import pandas as pd


def salary_summary(offers):
    groups = defaultdict(list)
    for offer in offers:
        for contract in offer["contracts"]:
            low, high = contract["minimum"], contract["maximum"]
            if low is None or high is None:
                continue
            key = tuple(contract[field] for field in ("kind", "currency", "basis", "period"))
            groups[key].append((float(low) + float(high)) / 2)
    result = []
    for key, values in sorted(groups.items()):
        series = pd.Series(values, dtype=float)
        q1, median, q3 = np.percentile(series.to_numpy(), [25, 50, 75])
        result.append(
            dict(zip(("kind", "currency", "basis", "period"), key, strict=True))
            | {
                "count": len(series),
                "mean": float(series.mean()),
                "q1": float(q1),
                "median": float(median),
                "q3": float(q3),
                "minimum": float(series.min()),
                "maximum": float(series.max()),
            }
        )
    return result
