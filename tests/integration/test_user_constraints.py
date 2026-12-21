import pytest
from sqlalchemy.exc import IntegrityError


def test_unique_username(database_session, user_factory):
    # Create and commit the first user.
    first_user = user_factory()

    # Override the generated username with an existing one.
    # The factory commits internally, so the exception
    # must be caught around the factory call.
    with pytest.raises(IntegrityError, match=r"users\.username"):
        user_factory(username=first_user.username)

    # A failed flush leaves the session inactive until an explicit rollback.
    database_session.rollback()


def test_unique_email(database_session, user_factory):
    first_user = user_factory()

    # Force the factory to use an existing email address.
    with pytest.raises(IntegrityError, match=r"users\.email"):
        user_factory(email=first_user.email)

    database_session.rollback()


def test_required_username(database_session, user_factory):
    # Override the valid default username.
    with pytest.raises(IntegrityError, match=r"users\.username"):
        user_factory(username=None)

    database_session.rollback()
