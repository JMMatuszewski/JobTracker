from decimal import Decimal

import pytest

from backend.services.analytics.salary import statistics


def test_standard_dataset():
    values = [
        Decimal("100"),
        Decimal("120"),
        Decimal("140"),
        Decimal("160"),
    ]
    expected = {
        "count": 4,
        "mean": 130.0,
        "median": 130.0,
        "minimum": 100.0,
        "maximum": 160.0,
        "std": 22.360679775,
        "q1": 115.0,
        "q3": 145.0,
        "iqr": 30.0,
        "p10": 106.0,
        "p90": 154.0,
    }
    result = statistics(values)
    for key, value in expected.items():
        assert result[key] == pytest.approx(value), f"Incorrect {key}"


def test_empty_dataset():
    values = []
    expected = {"count": 0, "histogram": []}
    result = statistics(values)
    assert result == expected


def test_single_value():
    values = [Decimal("100")]
    expected = {
        "count": 1,
        "mean": 100.0,
        "median": 100.0,
        "minimum": 100.0,
        "maximum": 100.0,
        "std": 0,
        "iqr": 0,
    }
    result = statistics(values)
    for key, value in expected.items():
        assert result[key] == pytest.approx(value), f"Incorrect {key}"


def test_histogram():
    values = [
        Decimal("100"),
        Decimal("120"),
        Decimal("140"),
        Decimal("160"),
    ]
    expected = [
        {"left": 100.0, "right": 130.0, "count": 2},
        {"left": 130.0, "right": 160.0, "count": 2},
    ]
    result = statistics(values)["histogram"]
    assert result == expected
    assert sum(item["count"] for item in result) == len(values)
