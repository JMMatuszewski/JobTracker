from datetime import timedelta

import pytest
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from backend.models.auth_session import AuthSession
from backend.models.user import User
from backend.utils.datetime import utc_now


def test_invalid_user_foreign_key(database_session):
    # Create an authentication session referencing
    # a user who does not exist.
    auth_session = AuthSession(
        user_id=999,
        refresh_token_hash="a" * 64,
        expires_at=utc_now() + timedelta(days=1),
    )

    database_session.add(auth_session)

    # SQLite should reject the invalid foreign key.
    with pytest.raises(IntegrityError, match="FOREIGN KEY constraint failed"):
        database_session.commit()

    database_session.rollback()


def test_user_auth_session_relationship(database_session):
    user = User(
        username="testuser",
        email="test@example.com",
        password_hash="dummy_hash",
    )

    auth_session = AuthSession(
        refresh_token_hash="a" * 64,
        expires_at=utc_now() + timedelta(days=1),
    )

    # Establish the relationship using ORM objects.
    # SQLAlchemy will populate the foreign key automatically.
    user.auth_sessions.append(auth_session)

    # Adding the user also registers the related session.
    database_session.add(user)
    database_session.commit()

    # Verify both sides of the relationship.
    assert auth_session.user_id == user.id
    assert auth_session.user is user
    assert auth_session in user.auth_sessions


def test_cascade_delete_auth_sessions(database_session, user_factory, auth_session_factory):
    user = user_factory()
    auth_session = auth_session_factory(user=user)

    user_id = user.id
    auth_session_id = auth_session.id

    # Use a fresh SQLAlchemy session so the relationship
    # is not already loaded into memory.
    with Session(database_session.get_bind()) as session:
        stored_user = session.get(User, user_id)

        assert stored_user is not None

        # Delete only the user.
        session.delete(stored_user)
        session.commit()

        # Verify that SQLite also deleted the dependent
        # authentication session through ON DELETE CASCADE.
        assert session.get(User, user_id) is None
        assert session.get(AuthSession, auth_session_id) is None
