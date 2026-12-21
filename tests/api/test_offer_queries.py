import pytest


@pytest.mark.parametrize(
    "params, expected_titles",
    [
        pytest.param(
            {"status": "Applied"},
            {"Automation Tester", "Data Engineer"},
            id="filter-status",
        ),
        pytest.param(
            {"technology": "python"},
            {"Python Developer", "Automation Tester"},
            id="filter-technology",
        ),
        pytest.param(
            {"arrangement": "remote"},
            {"Python Developer", "Automation Tester"},
            id="filter-arrangement",
        ),
        pytest.param(
            {"q": "PYTHON"},
            {"Python Developer"},
            id="case-insensitive-search",
        ),
        pytest.param(
            {
                "status": "Applied",
                "technology": "Python",
            },
            {"Automation Tester"},
            id="combined-filters",
        ),
    ],
)
def test_offer_filtering(
    authenticated_client,
    multiple_offers,
    params,
    expected_titles,
):
    response = authenticated_client.get(
        "/api/v1/job-offers",
        params=params,
    )

    assert response.status_code == 200

    actual_titles = {offer["title"] for offer in response.json()}

    assert actual_titles == expected_titles


def test_offer_sorting(
    authenticated_client,
    multiple_offers,
):
    response = authenticated_client.get(
        "/api/v1/job-offers",
        params={"sort": "title"},
    )

    assert response.status_code == 200

    titles = [offer["title"] for offer in response.json()]

    assert titles == [
        "Automation Tester",
        "Data Engineer",
        "Python Developer",
    ]


def test_offer_pagination(
    authenticated_client,
    multiple_offers,
):
    response = authenticated_client.get(
        "/api/v1/job-offers",
        params={
            "paged": True,
            "sort": "oldest",
            "offset": 1,
            "limit": 1,
        },
    )

    assert response.status_code == 200

    data = response.json()

    # Total matching records before pagination.
    assert data["total"] == 3

    # Only one record should be returned.
    assert len(data["items"]) == 1

    # Offset 1 skips the first record.
    assert data["items"][0]["id"] == multiple_offers[1]["id"]


def test_deleted_offer_filter(
    authenticated_client,
    created_offer,
):
    offer_id = created_offer["id"]

    response = authenticated_client.delete(f"/api/v1/job-offers/{offer_id}")

    assert response.status_code == 200

    active_response = authenticated_client.get("/api/v1/job-offers")

    deleted_response = authenticated_client.get(
        "/api/v1/job-offers",
        params={"deleted": True},
    )

    assert active_response.status_code == 200
    assert deleted_response.status_code == 200

    assert active_response.json() == []

    deleted_offers = deleted_response.json()

    assert len(deleted_offers) == 1
    assert deleted_offers[0]["id"] == offer_id
    assert deleted_offers[0]["deleted_at"] is not None
