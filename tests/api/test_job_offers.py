from backend.models.tracking import JobOffer


def test_create_job_offer(
    authenticated_client,
    job_offer_payload,
    registered_user,
):
    response = authenticated_client.post(
        "/api/v1/job-offers",
        json=job_offer_payload,
    )

    assert response.status_code == 201

    data = response.json()

    assert isinstance(data["id"], int)
    assert data["user_id"] == registered_user.id
    assert data["title"] == job_offer_payload["title"]
    assert data["company"] == job_offer_payload["company"]
    assert data["url"] == job_offer_payload["url"]
    assert data["status"] == "Saved"
    assert data["deleted_at"] is None

    # Technology order is not guaranteed by the API.
    assert set(data["required_technologies"]) == {
        "Python",
        "SQL",
    }


def test_created_offer_persisted(
    created_offer,
    database_session,
):
    # Retrieve the offer directly from the database.
    offer = database_session.get(
        JobOffer,
        created_offer["id"],
    )

    assert offer is not None
    assert offer.title == created_offer["title"]
    assert offer.user_id == created_offer["user_id"]
    assert offer.status == created_offer["status"]


def test_get_job_offer(
    authenticated_client,
    created_offer,
):
    offer_id = created_offer["id"]

    response = authenticated_client.get(f"/api/v1/job-offers/{offer_id}")

    assert response.status_code == 200

    data = response.json()

    assert data["id"] == offer_id
    assert data["title"] == created_offer["title"]
    assert data["company"] == created_offer["company"]


def test_get_nonexistent_job_offer(
    authenticated_client,
):
    response = authenticated_client.get("/api/v1/job-offers/999999")

    assert response.status_code == 404
    assert response.json()["detail"] == "Offer not found"


def test_update_job_offer(
    authenticated_client,
    created_offer,
    job_offer_payload,
):
    offer_id = created_offer["id"]

    updated_payload = {
        **job_offer_payload,
        "title": "Senior Python Developer",
        "attractiveness": 5,
    }

    response = authenticated_client.put(
        f"/api/v1/job-offers/{offer_id}",
        json=updated_payload,
    )

    assert response.status_code == 200

    data = response.json()

    assert data["id"] == offer_id
    assert data["title"] == "Senior Python Developer"
    assert data["attractiveness"] == 5

    # Verify that changes persist across requests.
    response = authenticated_client.get(f"/api/v1/job-offers/{offer_id}")

    assert response.status_code == 200
    assert response.json()["title"] == "Senior Python Developer"
    assert response.json()["attractiveness"] == 5


def test_update_job_offer_status(
    authenticated_client,
    created_offer,
):
    offer_id = created_offer["id"]

    response = authenticated_client.patch(
        f"/api/v1/job-offers/{offer_id}/status",
        json={
            "status": "Applied",
            "notes": "Application submitted",
        },
    )

    assert response.status_code == 200
    assert response.json()["status"] == "Applied"

    # Verify the associated status history.
    history_response = authenticated_client.get(f"/api/v1/job-offers/{offer_id}/history")

    assert history_response.status_code == 200

    history = history_response.json()

    assert len(history) == 2

    assert history[0]["status"] == "Saved"
    assert history[1]["status"] == "Applied"
    assert history[1]["notes"] == "Application submitted"


def test_soft_delete_job_offer(
    authenticated_client,
    created_offer,
    database_session,
):
    offer_id = created_offer["id"]

    response = authenticated_client.delete(f"/api/v1/job-offers/{offer_id}")

    assert response.status_code == 200
    assert response.json() == {"ok": True}

    # The record should still exist.
    offer = database_session.get(JobOffer, offer_id)

    assert offer is not None
    assert offer.deleted_at is not None


def test_restore_job_offer(
    authenticated_client,
    created_offer,
):
    offer_id = created_offer["id"]

    delete_response = authenticated_client.delete(f"/api/v1/job-offers/{offer_id}")

    assert delete_response.status_code == 200

    response = authenticated_client.post(f"/api/v1/job-offers/{offer_id}/restore")

    assert response.status_code == 200
    assert response.json()["id"] == offer_id
    assert response.json()["deleted_at"] is None


def test_permanently_delete_job_offer(
    authenticated_client,
    created_offer,
    database_session,
):
    offer_id = created_offer["id"]

    # JobTracker requires soft deletion first.
    response = authenticated_client.delete(f"/api/v1/job-offers/{offer_id}")

    assert response.status_code == 200

    # Permanently remove the offer.
    response = authenticated_client.delete(
        f"/api/v1/job-offers/{offer_id}",
        params={"permanent": True},
    )

    assert response.status_code == 200
    assert response.json() == {"ok": True}

    # Verify that the database record no longer exists.
    assert database_session.get(JobOffer, offer_id) is None

    # Verify that the API can no longer retrieve it.
    response = authenticated_client.get(f"/api/v1/job-offers/{offer_id}")

    assert response.status_code == 404


def test_permanent_delete_requires_soft_delete(
    authenticated_client,
    created_offer,
):
    offer_id = created_offer["id"]

    response = authenticated_client.delete(
        f"/api/v1/job-offers/{offer_id}",
        params={"permanent": True},
    )

    assert response.status_code == 409
    assert response.json()["detail"] == "Soft delete first"
