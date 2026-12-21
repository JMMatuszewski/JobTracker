from sqlalchemy import select

from backend.db.session import get_db
from backend.models.user import User


def test_readiness_without_migrations(api_client):
    response = api_client.get("/api/v1/ready")

    assert response.status_code == 503
    assert response.json()["detail"] == "Database migrations required"


def test_database_dependency_override(
    test_app,
    database_engine,
    user_factory,
):
    # Persist a user in the temporary database.
    user = user_factory()

    # Retrieve the replacement dependency.
    override = test_app.dependency_overrides[get_db]

    # Calling the dependency returns a generator.
    generator = override()

    # Retrieve the SQLAlchemy session from yield.
    session = next(generator)

    try:
        # Verify that the replacement session uses
        # our temporary database engine.
        assert session.get_bind() is database_engine

        # Verify that committed factory data is accessible
        # through a separate SQLAlchemy session.
        statement = select(User).where(User.id == user.id)

        stored_user = session.scalars(statement).one()

        assert stored_user.username == user.username

    finally:
        # Close the generator and release its session.
        generator.close()
