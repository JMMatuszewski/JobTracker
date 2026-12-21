from fastapi.testclient import TestClient


def test_token_refresh(authenticated_client):
    old_access = authenticated_client.cookies.get("jt_access")
    old_refresh = authenticated_client.cookies.get("jt_refresh")

    response = authenticated_client.post("/api/v1/auth/refresh")

    assert response.status_code == 200

    new_access = authenticated_client.cookies.get("jt_access")
    new_refresh = authenticated_client.cookies.get("jt_refresh")

    assert new_access is not None
    assert new_refresh is not None

    assert new_access != old_access
    assert new_refresh != old_refresh

    # The new access token must authenticate requests.
    response = authenticated_client.get("/api/v1/users/me")

    assert response.status_code == 200


def test_refresh_token_replay(
    authenticated_client,
    test_app,
):
    old_refresh = authenticated_client.cookies.get("jt_refresh")

    # Rotate the refresh token.
    response = authenticated_client.post("/api/v1/auth/refresh")

    assert response.status_code == 200

    # Use an independent client to replay the old token.
    with TestClient(
        test_app,
        headers={"X-JobTracker": "api"},
    ) as replay_client:
        replay_client.cookies.set(
            "jt_refresh",
            old_refresh,
        )

        response = replay_client.post("/api/v1/auth/refresh")

        assert response.status_code == 401
        assert response.json()["detail"] == "Invalid session"

    # Rejected replay must not invalidate the legitimate session.
    response = authenticated_client.get("/api/v1/users/me")

    assert response.status_code == 200


def test_revoked_session_rejects_access_token(
    authenticated_client,
    test_app,
):
    old_access = authenticated_client.cookies.get("jt_access")

    response = authenticated_client.post("/api/v1/auth/logout")

    assert response.status_code == 200

    # Attempt to reuse the previously valid access token.
    with TestClient(test_app) as replay_client:
        replay_client.cookies.set(
            "jt_access",
            old_access,
        )

        response = replay_client.get("/api/v1/users/me")

        assert response.status_code == 401
        assert response.json()["detail"] == ("Authentication required")
