from sqlalchemy import func, select
from sqlalchemy.orm import Session

from backend.models.user import User


def test_create_user(database_session):
    # Leave both flags unset so SQLAlchemy applies the model defaults.
    user = User(
        username="testuser",
        email="test@example.com",
        password_hash="dummy_hash",
    )

    # Act: register and persist the object.
    database_session.add(user)
    database_session.commit()

    # Assert: verify the generated primary key.
    assert user.id is not None

    # Verify default model values.
    assert user.is_active is True
    assert user.is_admin is False

    # Use a separate session to verify actual persistence,
    # rather than retrieving the already loaded ORM object.
    with Session(database_session.get_bind()) as verification:
        stored_user = verification.get(User, user.id)

        assert stored_user is not None
        assert stored_user.username == "testuser"
        assert stored_user.email == "test@example.com"


def test_read_user(database_session, user_factory):
    user = user_factory()

    expected_id, expected_email = user.id, user.email
    statement = select(User).where(User.username == user.username)

    # Detach the original so the query loads a new instance from the database.
    database_session.expunge(user)
    result = database_session.scalars(statement).one()

    assert result.id == expected_id
    assert result.email == expected_email


def test_update_user(database_session, user_factory):
    user = user_factory()

    # SQLAlchemy tracks changes to mapped attributes.
    user.email = "updated@example.com"
    database_session.commit()

    # Reload attributes directly from the database.
    database_session.refresh(user)

    assert user.email == "updated@example.com"


def test_delete_user(database_session, user_factory):
    user = user_factory()
    user_id = user.id

    # Mark the object for deletion and commit.
    database_session.delete(user)
    database_session.commit()

    # get() returns None when the record does not exist.
    assert database_session.get(User, user_id) is None


def test_rollback_uncommitted_user(database_session):
    # The factory would commit the INSERT before we could roll it back.
    user = User(
        username="testuser",
        email="test@example.com",
        password_hash="dummy_hash",
    )

    database_session.add(user)

    # Execute INSERT without committing the transaction.
    database_session.flush()

    user_id = user.id

    # Verify that the record exists within the transaction.
    assert database_session.get(User, user_id) is not None

    # Undo the uncommitted INSERT.
    database_session.rollback()

    # The record should no longer exist.
    assert database_session.get(User, user_id) is None


def test_rollback_committed_user(database_session, user_factory):
    user = user_factory()
    user_id = user.id

    # The factory committed the INSERT. Start a new transaction by reading
    # the row, then roll back and verify the row still exists.
    database_session.refresh(user)
    database_session.rollback()

    database_session.expunge(user)
    assert database_session.get(User, user_id) is not None


def test_database_initially_empty(database_session):
    # Generate SELECT COUNT(*) FROM users.
    statement = select(func.count()).select_from(User)

    # Execute the query and retrieve the count.
    count = database_session.scalar(statement)

    assert count == 0
