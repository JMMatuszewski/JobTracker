def test_multiple_users(user_factory):
    first = user_factory()
    second = user_factory()

    # Each call should create an independent user.
    assert first.id != second.id
    assert first.username != second.username
    assert first.email != second.email


def test_custom_user(user_factory):
    # Verify that factory defaults can be overridden.
    user = user_factory(
        username="admin",
        is_admin=True,
        is_active=False,
    )

    assert user.username == "admin"
    assert user.is_admin is True
    assert user.is_active is False


def test_multiple_auth_sessions(
    user_factory,
    auth_session_factory,
):
    user = user_factory()

    # Create two authentication sessions for the same user.
    first = auth_session_factory(user=user)
    second = auth_session_factory(user=user)

    assert first.id != second.id
    assert first.user_id == user.id
    assert second.user_id == user.id

    assert len(user.auth_sessions) == 2


def test_automatic_user_creation(auth_session_factory):
    # The factory should create a user automatically.
    auth_session = auth_session_factory()

    assert auth_session.user is not None
    assert auth_session.user_id == auth_session.user.id
