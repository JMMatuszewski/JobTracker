import pytest
from pwdlib import PasswordHash
from sqlalchemy import select

from backend.models.user import User
from backend.services import login_limits


def test_successful_registration(
    api_client,
    registration_payload,
):
    response = api_client.post(
        "/api/v1/auth/register",
        json=registration_payload,
    )

    assert response.status_code == 201

    data = response.json()

    assert isinstance(data["id"], int)
    assert data["username"] == registration_payload["username"]
    assert data["email"] == registration_payload["email"]
    assert data["is_active"] is True
    assert data["is_admin"] is False

    # Sensitive information must not be returned.
    assert "password" not in data
    assert "password_hash" not in data


def test_registration_password_hash(
    api_client,
    registration_payload,
    database_session,
):
    response = api_client.post(
        "/api/v1/auth/register",
        json=registration_payload,
    )

    assert response.status_code == 201

    statement = select(User).where(User.username == registration_payload["username"])

    user = database_session.scalars(statement).one()

    # Password must not be stored as plain text.
    assert user.password_hash != registration_payload["password"]

    # Verify that the stored hash matches the original password.
    password_hasher = PasswordHash.recommended()

    assert password_hasher.verify(
        registration_payload["password"],
        user.password_hash,
    )


def test_duplicate_registration(
    api_client,
    registration_payload,
    registered_user,
):
    response = api_client.post(
        "/api/v1/auth/register",
        json=registration_payload,
    )

    assert response.status_code == 409
    assert response.json()["detail"] == "Duplicate value"


def test_successful_login(
    api_client,
    registered_user,
    login_credentials,
):
    response = api_client.post(
        "/api/v1/auth/login",
        json=login_credentials,
    )

    assert response.status_code == 200

    assert response.json()["id"] == registered_user.id

    # Verify that authentication cookies were issued.
    assert "jt_access" in response.cookies
    assert "jt_refresh" in response.cookies

    # Verify that TestClient stored the cookies.
    assert "jt_access" in api_client.cookies
    assert "jt_refresh" in api_client.cookies


@pytest.mark.parametrize(
    "overrides",
    [
        pytest.param(
            {"password": "IncorrectPassword!"},
            id="incorrect-password",
        ),
        pytest.param(
            {"username": "nonexistent-user"},
            id="nonexistent-user",
        ),
        pytest.param(
            {"password": ""},
            id="empty-password",
        ),
        pytest.param(
            {"username": ""},
            id="empty-username",
        ),
    ],
)
def test_invalid_login(
    api_client,
    registered_user,
    login_credentials,
    overrides,
):
    credentials = {
        **login_credentials,
        **overrides,
    }

    response = api_client.post(
        "/api/v1/auth/login",
        json=credentials,
    )

    assert response.status_code == 401
    assert response.json()["detail"] == "Invalid credentials"

    assert "jt_access" not in response.cookies
    assert "jt_refresh" not in response.cookies


def test_authenticated_user_profile(
    authenticated_client,
    registered_user,
):
    response = authenticated_client.get("/api/v1/users/me")

    assert response.status_code == 200

    data = response.json()

    assert data["id"] == registered_user.id
    assert data["username"] == registered_user.username
    assert data["email"] == registered_user.email


def test_unauthenticated_user_profile(api_client):
    response = api_client.get("/api/v1/users/me")

    assert response.status_code == 401
    assert response.json()["detail"] == "Authentication required"


def test_login_creates_session(authenticated_client):
    response = authenticated_client.get("/api/v1/users/me/sessions")

    assert response.status_code == 200

    sessions = response.json()

    assert len(sessions) == 1
    assert sessions[0]["current"] is True
    assert sessions[0]["state"] == "active"


def test_logout(authenticated_client):
    response = authenticated_client.post("/api/v1/auth/logout")

    assert response.status_code == 200
    assert response.json() == {"ok": True}

    # Authentication cookies should have been removed.
    assert "jt_access" not in authenticated_client.cookies
    assert "jt_refresh" not in authenticated_client.cookies

    # Protected endpoints must no longer be accessible.
    response = authenticated_client.get("/api/v1/users/me")

    assert response.status_code == 401


def test_login_rate_limit(
    api_client,
    registered_user,
    login_credentials,
    monkeypatch,
):
    # Reduce the account limit for this test only.
    monkeypatch.setattr(
        login_limits.settings,
        "login_account_limit",
        3,
    )

    monkeypatch.setattr(
        login_limits.settings,
        "login_ip_limit",
        100,
    )

    credentials = {
        **login_credentials,
        "password": "IncorrectPassword!",
    }

    # The first three attempts should fail normally.
    for _ in range(3):
        response = api_client.post(
            "/api/v1/auth/login",
            json=credentials,
        )

        assert response.status_code == 401

    # The fourth attempt should be rate-limited.
    response = api_client.post(
        "/api/v1/auth/login",
        json=credentials,
    )

    assert response.status_code == 429
    assert response.json()["detail"] == "Too many login attempts"

    assert response.headers["Retry-After"] == str(login_limits.settings.login_window_seconds)
