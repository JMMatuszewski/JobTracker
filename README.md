# JobTracker

A personal job application tracker and an automation learning project. Track offers and their status history, import and export CSV, plan interviews, store private attachments and explore dashboard and analytics reports. The separate Automation Playground provides repeatable browser exercises.

The application uses Python 3.14, uv, FastAPI, SQLAlchemy, SQLite, Alembic and Bokeh. FullCalendar and Luxon assets are bundled locally. Stage II is for user-authored pytest and Playwright work.

## Start a testing instance

Use PowerShell from the repository root with uv available. On a new checkout configure a private SECRET_KEY of at least 32 characters using the environment or a local .env based on .env.example. Use a unique random value per environment. Keep local secrets out of version control.

```powershell
$env:ENVIRONMENT = "testing"
uv sync --locked
uv run alembic upgrade head
uv run alembic check
uv run python run.py
```

Open [JobTracker](http://127.0.0.1:5006/) and register an account or use existing testing data. Use the exact configured hostname. The private API defaults to port 8000. The launcher checks readiness of both services. Stop it with Ctrl+C. Startup never requires a reset.

## Guides

- [Stage II readiness and isolation](docs/STAGE_II_READINESS.md)
- [UI locators and browser boundaries](docs/UI_LOCATORS.md)
- [Data and optional destructive reseeding](docs/TEST_DATA.md)
- [Authentication](docs/AUTHENTICATION.md) and [architecture](docs/ARCHITECTURE.md)
- [CSV exchange](docs/CSV_FORMAT.md) and [analytics definitions](docs/ANALYTICS.md)
- [Project specification](docs/PROJECT_SPECIFICATION.md), [development status](docs/DEVELOPMENT_STATUS.md) and [testing strategy](docs/TESTING_STRATEGY.md)

The local configuration is intended for learning. Review the authentication deployment constraints before exposing a service outside a trusted machine.
