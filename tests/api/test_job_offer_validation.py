import pytest


@pytest.mark.parametrize(
    "overrides, error_type, error_loc, error_msg",
    [
        pytest.param(
            {"title": ""},
            "string_too_short",
            ["title"],
            "Invalid value",
            id="empty-title",
        ),
        pytest.param(
            {"url": "invalid-url"},
            "url_parsing",
            ["url"],
            "Invalid value",
            id="invalid-url",
        ),
        pytest.param(
            {"attractiveness": 0},
            "greater_than_equal",
            ["attractiveness"],
            "Invalid value",
            id="rating-below-minimum",
        ),
        pytest.param(
            {"attractiveness": 6},
            "less_than_equal",
            ["attractiveness"],
            "Invalid value",
            id="rating-above-maximum",
        ),
        pytest.param(
            {"status": "InvalidStatus"},
            "literal_error",
            ["status"],
            "Invalid value",
            id="invalid-status",
        ),
        pytest.param(
            {
                "publication_date": "2026-02-01",
                "expiration_date": "2026-01-01",
            },
            "value_error",
            [],
            "Invalid dates",
            id="invalid-date-range",
        ),
        pytest.param(
            {
                "required_technologies": ["Python"],
                "optional_technologies": ["python"],
            },
            "value_error",
            [],
            "Technology overlap",
            id="overlapping-technologies",
        ),
        pytest.param(
            {
                "contracts": [
                    {
                        "kind": "B2B",
                        "minimum": 150,
                        "maximum": 100,
                    }
                ]
            },
            "value_error",
            ["contracts", 0],
            "Minimum exceeds maximum",
            id="invalid-salary-range",
        ),
    ],
)
def test_job_offer_validation(
    authenticated_client,
    job_offer_payload,
    overrides,
    error_type,
    error_loc,
    error_msg,
):
    payload = {
        **job_offer_payload,
        **overrides,
    }

    response = authenticated_client.post(
        "/api/v1/job-offers",
        json=payload,
    )

    assert response.status_code == 422

    errors = response.json()["detail"]

    assert any(
        error["type"] == error_type and error["loc"] == error_loc and error["msg"] == error_msg
        for error in errors
    ), errors


def test_duplicate_job_offer(
    authenticated_client,
    created_offer,
    job_offer_payload,
):
    response = authenticated_client.post(
        "/api/v1/job-offers",
        json=job_offer_payload,
    )

    assert response.status_code == 409
