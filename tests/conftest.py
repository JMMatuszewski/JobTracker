from collections.abc import Generator
from datetime import timedelta
from itertools import count
from uuid import uuid4

import pytest
from sqlalchemy import create_engine, event
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session

# Importing models registers their tables in Base.metadata.
import backend.models  # noqa: F401
from backend.db.base import Base
from backend.models.auth_session import AuthSession
from backend.models.user import User
from backend.utils.datetime import utc_now
from backend.utils.names import normalized_name


@pytest.fixture
def database_engine(tmp_path) -> Generator[Engine]:
    # Each test receives its own temporary database file.
    database_path = tmp_path / "test.db"

    # Create an independent engine.
    # We do not use the application's existing database engine.
    engine = create_engine(
        f"sqlite:///{database_path}",
        connect_args={
            "check_same_thread": False,
            "timeout": 5.0,
        },
    )

    # Execute this function whenever a new database
    # connection is established.
    @event.listens_for(engine, "connect")
    def configure_sqlite(dbapi_connection, connection_record):
        # Register JobTracker's custom SQLite function.
        dbapi_connection.create_function(
            "fold_name",
            1,
            lambda value: normalized_name(value).casefold(),
            deterministic=True,
        )

        # SQLite does not enforce foreign keys by default.
        cursor = dbapi_connection.cursor()
        try:
            cursor.execute("PRAGMA foreign_keys = ON")
        finally:
            cursor.close()

    try:
        # Create tables based on the registered ORM models.
        Base.metadata.create_all(engine)

        # Provide the engine to dependent fixtures.
        yield engine

    finally:
        # Release database connections after the test.
        engine.dispose()


@pytest.fixture
def database_session(database_engine) -> Generator[Session]:
    # Match the session configuration used by JobTracker.
    with Session(
        database_engine,
        autoflush=False,
        expire_on_commit=False,
    ) as session:
        # Provide the session to the test.
        yield session

    # The context manager automatically closes the session.


@pytest.fixture
def user_factory(database_session):
    # Generate sequential numbers to ensure unique
    # usernames and email addresses within each test.
    sequence = count(1)

    def create_user(**overrides) -> User:
        number = next(sequence)

        # Define default values for a valid user.
        data = {
            "username": f"testuser{number}",
            "email": f"testuser{number}@example.com",
            "password_hash": "dummy_hash",
            "is_active": True,
            "is_admin": False,
        }

        # Allow individual tests to override default values.
        data.update(overrides)

        user = User(**data)

        # Persist the user in the temporary database.
        database_session.add(user)
        database_session.commit()

        return user

    # Return the factory function, not a User object.
    return create_user


@pytest.fixture
def auth_session_factory(database_session, user_factory):

    def create_auth_session(
        user=None,
        **overrides,
    ) -> AuthSession:

        # Automatically create a user if none was provided.
        if user is None:
            user = user_factory()

        data = {
            "user_id": user.id,
            "refresh_token_hash": uuid4().hex + uuid4().hex,
            "expires_at": utc_now() + timedelta(days=1),
            "remember_me": False,
        }

        data.update(overrides)

        auth_session = AuthSession(**data)

        database_session.add(auth_session)
        database_session.commit()

        return auth_session

    return create_auth_session
