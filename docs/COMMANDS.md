# Local commands and environments

Run PowerShell from the repository root. Follow [setup and startup](../README.md#start-a-testing-instance) for Python, locked dependencies, a local signing key and migrations. Use [the test instructions](../README.md#run-the-tests) for browser installation and the reset warning.

## Select and inspect an environment

Stop both services with Ctrl+C before switching. Each PowerShell session has its own environment. A running server keeps its original settings. The available modes are `development`, `testing` and `production`. Use testing for verification. Production mode disables the Playground and requires separate deployment review.

```powershell
$env:ENVIRONMENT = "testing"
git check-ignore -v .env
uv run --locked python -c "from backend.core.config import get_settings; s=get_settings(); print(s.environment, s.database_path, s.api_url, s.frontend_url, s.playground_enabled, s.test_endpoints_enabled)"
uv run --locked alembic current
```

Check the resolved path before migrations. Run `uv run --locked alembic upgrade head` only for the intended database, then `uv run --locked alembic check`. To clear the override, run `Remove-Item Env:ENVIRONMENT -ErrorAction SilentlyContinue`. Verify settings again before restarting. The local configuration or application default will apply.

For manual work, start with `uv run --locked python run.py`. Open [the app](http://127.0.0.1:5006/), [Playground](http://127.0.0.1:5006/playground) or [API docs](http://127.0.0.1:8000/docs). Stop both services before E2E tests. The session fixture owns startup, reseeding and shutdown. Never run a separate reset as preparation for pytest. See [offline seed options](STAGE_II_READINESS.md#isolation-and-data) for separately authorized manual resets and [synthetic data](TEST_DATA.md) for seed accounts.

For normal local development, set `$env:ENVIRONMENT = "development"` in a separate session. The production selector is `$env:ENVIRONMENT = "production"`. Keep verification and any authorized reseeding in testing.

## Dependency and quality checks

```powershell
$env:ENVIRONMENT = "testing"
uv --version
uv run --locked python --version
uv lock --check
uv tree --locked --depth 1
uv run --locked ruff check .
uv run --locked ruff format --check .
uv run --locked pytest --collect-only -q
```

Omit `--depth 1` for the full dependency tree. To apply fixes locally, run `uv run --locked ruff check . --fix` followed by `uv run --locked ruff format .`. Review both `git diff` and `git diff --cached` before committing. Use `git config --get user.name` and `git config --get user.email` privately to check the identity used for future commits. Keep personal configuration and credentials out of shared notes.

## Temporary authentication settings

For manual expiry and throttling exercises, run the following in a fresh testing session after setup.

    $env:ENVIRONMENT = "testing"
    $env:ACCESS_SECONDS = "10"
    $env:SESSION_SECONDS = "120"
    $env:LOGIN_WINDOW_SECONDS = "30"
    $env:LOGIN_ACCOUNT_LIMIT = "3"
    uv run --locked python run.py

After checks, stop the app and remove the overrides:

    Remove-Item Env:ACCESS_SECONDS -ErrorAction SilentlyContinue
    Remove-Item Env:SESSION_SECONDS -ErrorAction SilentlyContinue
    Remove-Item Env:LOGIN_WINDOW_SECONDS -ErrorAction SilentlyContinue
    Remove-Item Env:LOGIN_ACCOUNT_LIMIT -ErrorAction SilentlyContinue

Restart in the desired environment. Removing ENVIRONMENT alone does not remove these additional overrides.
