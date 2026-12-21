import pytest


@pytest.mark.parametrize(
    "method",
    ["GET", "PUT", "DELETE"],
)
def test_cannot_access_another_users_offer(
    second_authenticated_client,
    created_offer,
    job_offer_payload,
    method,
):
    offer_id = created_offer["id"]

    # PUT requires a valid request body.
    kwargs = {"json": job_offer_payload} if method == "PUT" else {}

    response = second_authenticated_client.request(
        method,
        f"/api/v1/job-offers/{offer_id}",
        **kwargs,
    )

    assert response.status_code == 404
    assert response.json()["detail"] == "Offer not found"


def test_offer_list_respects_ownership(
    authenticated_client,
    second_authenticated_client,
    created_offer,
    job_offer_payload,
):
    response = second_authenticated_client.post(
        "/api/v1/job-offers",
        json={
            **job_offer_payload,
            "title": "Second User Offer",
            "url": "https://example.com/jobs/second-offer",
        },
    )

    assert response.status_code == 201

    second_offer = response.json()

    first_response = authenticated_client.get("/api/v1/job-offers")

    second_response = second_authenticated_client.get("/api/v1/job-offers")

    assert first_response.status_code == 200
    assert second_response.status_code == 200

    assert {offer["id"] for offer in first_response.json()} == {created_offer["id"]}

    assert {offer["id"] for offer in second_response.json()} == {second_offer["id"]}
