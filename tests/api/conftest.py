from collections.abc import Generator

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from pwdlib import PasswordHash
from sqlalchemy.orm import Session

from backend.core.config import Environment, get_settings
from backend.db.session import get_db
from backend.main import create_app
from backend.services import login_limits


@pytest.fixture
def test_app(database_engine) -> Generator[FastAPI]:
    # Safety check: prevent API tests from running
    # under development or production configuration.
    assert get_settings().environment == Environment.TESTING

    # Create an independent FastAPI application for each test.
    app = create_app()

    def override_get_db() -> Generator[Session]:
        # Create a separate session for each HTTP request,
        # connected to our temporary database engine.
        with Session(
            database_engine,
            autoflush=False,
            expire_on_commit=False,
        ) as session:
            try:
                yield session

            except Exception:
                session.rollback()
                raise

    # Replace the application's original database dependency.
    app.dependency_overrides[get_db] = override_get_db

    try:
        # Provide the configured application to the test.
        yield app

    finally:
        # Remove dependency overrides after test execution.
        app.dependency_overrides.clear()


@pytest.fixture
def api_client(test_app) -> Generator[TestClient]:
    # Create a client using our isolated FastAPI application.
    with TestClient(
        test_app,
        headers={"X-JobTracker": "api"},
    ) as client:
        yield client


@pytest.fixture
def registration_payload():
    return {
        "username": "apiuser",
        "email": "apiuser@example.com",
        "password": "TestPassword123!",
        "confirmation": "TestPassword123!",
    }


@pytest.fixture
def login_credentials():
    return {
        "username": "apiuser",
        "password": "TestPassword123!",
    }


@pytest.fixture
def registered_user(user_factory, login_credentials):
    # Generate a valid password hash using Argon2.
    password_hasher = PasswordHash.recommended()

    password_hash = password_hasher.hash(login_credentials["password"])

    # Create an existing user without calling registration.
    return user_factory(
        username=login_credentials["username"],
        email="apiuser@example.com",
        password_hash=password_hash,
    )


@pytest.fixture
def authenticated_client(
    api_client,
    registered_user,
    login_credentials,
):
    # Authenticate using the real login endpoint.
    response = api_client.post(
        "/api/v1/auth/login",
        json=login_credentials,
    )

    assert response.status_code == 200

    # Authentication cookies are now stored in the client.
    return api_client


@pytest.fixture
def job_offer_payload():
    return {
        "title": "Python Developer",
        "company": "Example Company",
        "url": "https://example.com/jobs/python-developer",
        "location": "Gdynia",
        "status": "Saved",
        "availability": "Active",
        "attractiveness": 4,
        "chance": 3,
        "required_technologies": ["Python", "SQL"],
        "work_arrangements": ["remote"],
    }


@pytest.fixture
def created_offer(authenticated_client, job_offer_payload):
    # Create an offer using the actual API endpoint.
    response = authenticated_client.post(
        "/api/v1/job-offers",
        json=job_offer_payload,
    )

    assert response.status_code == 201, response.text

    return response.json()


@pytest.fixture(autouse=True)
def isolate_login_limits(monkeypatch):
    # Replace the shared dictionary with an empty dictionary
    # for the duration of each API test.
    monkeypatch.setattr(login_limits, "attempts", {})

    # Reset the cleanup timer.
    monkeypatch.setattr(login_limits, "next_cleanup", 0.0)


@pytest.fixture
def second_authenticated_client(test_app, user_factory):
    password = "SecondPassword123!"

    user = user_factory(
        username="seconduser",
        email="seconduser@example.com",
        password_hash=PasswordHash.recommended().hash(password),
    )

    # Independent client with its own authentication cookies.
    with TestClient(
        test_app,
        headers={"X-JobTracker": "api"},
    ) as client:
        response = client.post(
            "/api/v1/auth/login",
            json={
                "username": user.username,
                "password": password,
            },
        )

        assert response.status_code == 200

        yield client


@pytest.fixture
def multiple_offers(
    authenticated_client,
    job_offer_payload,
):
    scenarios = [
        {
            "title": "Python Developer",
            "status": "Saved",
            "required_technologies": ["Python"],
            "work_arrangements": ["remote"],
        },
        {
            "title": "Automation Tester",
            "status": "Applied",
            "required_technologies": ["Python", "Playwright"],
            "work_arrangements": ["remote"],
        },
        {
            "title": "Data Engineer",
            "status": "Applied",
            "required_technologies": ["SQL"],
            "work_arrangements": ["hybrid"],
        },
    ]

    offers = []

    for index, scenario in enumerate(scenarios):
        payload = {
            **job_offer_payload,
            **scenario,
            "url": f"https://example.com/jobs/{index}",
        }

        response = authenticated_client.post(
            "/api/v1/job-offers",
            json=payload,
        )

        assert response.status_code == 201, response.text

        offers.append(response.json())

    return offers
