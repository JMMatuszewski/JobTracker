def test_regular_user_cannot_access_admin(
    authenticated_client,
):
    response = authenticated_client.get("/api/v1/admin/users")

    assert response.status_code == 403
    assert response.json()["detail"] == "Administrator required"


def test_admin_can_access_admin(
    api_client,
    registered_user,
    login_credentials,
    database_session,
):
    # Grant administrator permissions.
    registered_user.is_admin = True
    database_session.commit()

    login_response = api_client.post(
        "/api/v1/auth/login",
        json=login_credentials,
    )

    assert login_response.status_code == 200

    response = api_client.get("/api/v1/admin/users")

    assert response.status_code == 200

    users = response.json()

    assert any(user["id"] == registered_user.id and user["is_admin"] is True for user in users)
