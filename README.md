# JobTracker

A personal job application tracker and an automation learning project. Track offers and their status history, import and export CSV, plan interviews, store private attachments and explore dashboard and analytics reports. The separate Automation Playground provides repeatable browser exercises.

The application uses Python 3.14, uv, FastAPI, SQLAlchemy, SQLite, Alembic and Bokeh. FullCalendar and Luxon assets are bundled locally. The test suite uses pytest and Playwright.

## How it works

The browser connects to Bokeh on port 5006. Bokeh renders the dashboard, offer editor and analytics views and uses asynchronous HTTPX calls to the FastAPI service on port 8000. FastAPI enforces ownership and manages SQLite data through SQLAlchemy. Alembic versions the schema. Attachments live in environment-specific storage.

The [Automation Playground](http://127.0.0.1:5006/playground) is a standalone page available in testing and development. Try adding a delayed element, interacting with nested frames and shadow roots, or intercepting a paginated request. Playground requests originate in the browser, so Playwright can intercept them. Main application API calls originate in Python.

Implemented workflows include registration and revocable sessions, searchable offers, bulk updates, CSV preview and import, interview scheduling with overlap warnings, and salary comparisons by compatible units. Planned work includes broader browser coverage, CI and containerization. Password recovery and production deployment remain outside the current scope.

## Start a testing instance

Use PowerShell from the repository root with uv available. On a new checkout configure a private SECRET_KEY of at least 32 characters using the environment or a local .env based on .env.example. Use a unique random value per environment. Keep local secrets out of version control.

```powershell
$env:ENVIRONMENT = "testing"
uv sync --locked
# Generate a session-only testing key if you have no local configuration.
$env:SECRET_KEY = uv run --locked python -c "import secrets; print(secrets.token_urlsafe(48))"
uv run alembic upgrade head
uv run alembic check
uv run python run.py
```

Open [JobTracker](http://127.0.0.1:5006/) and register an account or use existing testing data. Use the exact configured hostname. The private API defaults to port 8000. The launcher checks readiness of both services. Stop it with Ctrl+C. Startup never requires a reset.

## Run the tests

Use the same PowerShell session after setup and migration. Unit tests cover normalization and salary calculations. Integration tests use temporary SQLite files. API tests override the database dependency in FastAPI TestClient to exercise validation, sessions and ownership.

```powershell
$env:ENVIRONMENT = "testing"
uv run --locked pytest -n 0 tests/unit tests/integration tests/api
```

**The full suite replaces testing data and removes generated testing attachments.** Stop both services first. Use a disposable checkout and proceed only with permission to reset its testing data. The E2E session fixture seeds synthetic accounts and offers relative to today, launches both services and shuts them down after the tests. Each test uses a fresh browser context. Keep the suite sequential because browser tests share a database and ports.

```powershell
$env:ENVIRONMENT = "testing"
uv run --locked playwright install chromium
uv run --locked pytest -n 0
```

Pytest uses importlib mode by default via `pyproject.toml`, so API and browser modules can share filenames. The same reset warning applies to plain `uv run pytest`. Browser tests exercise login, navigation, delayed content and offer filtering. The creation test checks the title and company together after saving and again after returning from the dashboard.

## Guides

- [PowerShell commands and environment switching](docs/COMMANDS.md)

- [Stage II readiness and isolation](docs/STAGE_II_READINESS.md)
- [UI locators and browser boundaries](docs/UI_LOCATORS.md)
- [Data and optional destructive reseeding](docs/TEST_DATA.md)
- [Authentication](docs/AUTHENTICATION.md) and [architecture](docs/ARCHITECTURE.md)
- [CSV exchange](docs/CSV_FORMAT.md) and [analytics definitions](docs/ANALYTICS.md)
- [Project specification](docs/PROJECT_SPECIFICATION.md), [development status](docs/DEVELOPMENT_STATUS.md) and [testing strategy](docs/TESTING_STRATEGY.md)

The local configuration is intended for learning. Review the authentication deployment constraints before exposing a service outside a trusted machine.
