import pytest
from sqlalchemy import func, select

from backend.models.user import User


@pytest.mark.parametrize(
    "overrides, removed_fields, error_type, error_loc, error_msg",
    [
        pytest.param(
            {},
            ["username"],
            "missing",
            ["username"],
            "Invalid value",
            id="missing-username",
        ),
        pytest.param(
            {"username": "ab"},
            [],
            "string_too_short",
            ["username"],
            "Invalid value",
            id="short-username",
        ),
        pytest.param(
            {"email": "invalid-email"},
            [],
            "value_error",
            ["email"],
            "Invalid value",
            id="invalid-email",
        ),
        pytest.param(
            {"confirmation": "DifferentPassword123!"},
            [],
            "value_error",
            [],
            "Passwords differ",
            id="password-mismatch",
        ),
        pytest.param(
            {"username": "a" * 31},
            [],
            "string_too_long",
            ["username"],
            "Invalid value",
            id="username-too-long",
        ),
        pytest.param(
            {"username": "invalid user"},
            [],
            "string_pattern_mismatch",
            ["username"],
            "Invalid value",
            id="invalid-username-characters",
        ),
        pytest.param(
            {
                "password": "a" * 11,
                "confirmation": "a" * 11,
            },
            [],
            "string_too_short",
            ["password"],
            "Invalid value",
            id="password-below-minimum",
        ),
        pytest.param(
            {},
            ["email"],
            "missing",
            ["email"],
            "Invalid value",
            id="missing-email",
        ),
    ],
)
def test_registration_validation(
    api_client,
    registration_payload,
    overrides,
    removed_fields,
    error_type,
    error_loc,
    error_msg,
):
    # Start with a valid registration payload.
    payload = {**registration_payload, **overrides}

    # Remove fields when testing missing required values.
    for field in removed_fields:
        payload.pop(field)

    response = api_client.post(
        "/api/v1/auth/register",
        json=payload,
    )

    assert response.status_code == 422

    errors = response.json()["detail"]

    assert any(
        error["type"] == error_type and error["loc"] == error_loc and error["msg"] == error_msg
        for error in errors
    ), errors


def test_invalid_registration_does_not_create_user(
    api_client,
    database_session,
):
    payload = {
        "username": "testuser",
        "email": "tester@example.com",
        "password": "short",
        "confirmation": "short",
    }

    response = api_client.post(
        "/api/v1/auth/register",
        json=payload,
    )

    assert response.status_code == 422

    # Count users stored in our temporary database.
    statement = select(func.count()).select_from(User)

    user_count = database_session.scalar(statement)

    # Invalid registration must not create a user.
    assert user_count == 0
