# Stage II handoff

The application is ready for representative, sequential, user-authored API and browser exercises. This assessment covers local testing. No fixtures, completed tests, Page Objects, browser drivers or parallel execution infrastructure were added.

## Start and stop

Use Python 3.14 and uv from the repository root. See [README](../README.md) for private configuration on a fresh checkout. Set ENVIRONMENT explicitly in every PowerShell session that runs the app, migrations or data commands.

```powershell
$env:ENVIRONMENT = "testing"
uv sync --locked
uv run alembic upgrade head
uv run alembic current
uv run alembic check
uv run python run.py
```

The expected head is 91dc120abef1. Batch J adds no migration. The launcher checks FastAPI at http://127.0.0.1:8000/api/v1/ready and the Bokeh server at http://127.0.0.1:5006/account/login. Open http://127.0.0.1:5006/ after both report ready. Ctrl+C in the launcher terminal stops the services. A login redirect at / is expected.

## Isolation and data

- Testing uses data/databases/testing.db, data/uploads/testing and logs/testing. Never use development or production for disposable accounts, destructive operations or migration rehearsal.
- A fresh migrated database can be used with a disposable registration. Fixed seed IDs require the corresponding seed. Admin rights require an existing testing administrator or an explicitly authorized offline seed. No HTTP reset or role bypass exists.
- For a separate instance use a clean checkout in a different directory with its own local settings and private key. Do not copy databases, uploads, credentials, virtual environments or logs. Before launching, set BACKEND_PORT and FRONTEND_PORT to distinct unused values. The configured browser origin must match the frontend exactly. Use a fresh browser profile or context because cookies are shared across ports on the same host. Ports alone do not isolate data.
- Use separate accounts and unique URLs within a run. Keep independent cookie jars for API users. Delete temporary files and records you own. Some dictionary entries are shared across users. A disposable checkout is preferable for dictionary changes. Avoid concurrent writers and resets on the shared database.

### Optional destructive reseeding

**Stop both servers and obtain explicit permission for the specific testing reset first.** Each command below replaces all testing rows and cleans generated testing attachments. Choose only one command. No reset is needed for routine startup.

```powershell
$env:ENVIRONMENT = "testing"
uv run alembic upgrade head
# Fixed anchor and default IDs
uv run python -m scripts.reset_testing --confirm-reset
# Alternative with dates relative to the current UTC day
uv run python -m scripts.reset_testing --confirm-reset --today
# Alternative with additional analytical examples
uv run python -m scripts.reset_testing --confirm-reset --analytics
```

The fixed anchor is January 15, 2026 at 12:00 UTC. The real application clock keeps moving. The optional profile can also be combined with --today. See [TEST_DATA.md](TEST_DATA.md) for identities, owner boundaries, default records, dates and analytics examples. Check file cleanup warnings after a reset.

## Authentication

Use the native frontend forms for browser sign-in. Direct API clients use /api/v1/auth/login and retain their own response cookies. Unsafe requests require the X-JobTracker header with value api. The internal API rejects browser mutation headers. Browser forms require matching Origin and Host. The opaque HttpOnly handle binds Bokeh documents to the frontend process. Restarting that process requires a fresh login. Revocation is enforced on protected requests and periodically checked by active documents. Browser session restoration varies by browser.

For short lifetime exercises set optional overrides **before startup** in a dedicated testing shell. The following example makes throttling and expiry easy to observe.

```powershell
$env:ENVIRONMENT = "testing"
$env:ACCESS_SECONDS = "10"
$env:SESSION_SECONDS = "120"
$env:LOGIN_WINDOW_SECONDS = "30"
$env:LOGIN_ACCOUNT_LIMIT = "3"
$env:LOGIN_IP_LIMIT = "20"
uv run python run.py
```

Close the shell to discard process overrides. Use normal lifetimes for other work. Throttling state is per backend process. See [AUTHENTICATION.md](AUTHENTICATION.md) for cookie, rotation, replay, revocation and deployment constraints.

## Available exercises

| Surface | Scope |
| --- | --- |
| Accounts | Registration, login, remember me, profile, password changes, sessions, user activation, technology creation |
| Dashboard | Clickable cohorts, conversion, attention windows, recent activity and upcoming events |
| Offers | Structured editor, tags, multi-contract compensation, validation, history, duplicates, filters, sort, pages, visible columns, selection, bulk changes, trash, restore and permanent deletion |
| Exchange | CSV template, preview, strict and skip modes, export scopes and browser downloads. See [CSV_FORMAT.md](CSV_FORMAT.md). |
| Recruitment | Warsaw time, calendar and table, drag, resize, overlap decisions, history and private attachments |
| Analytics | Market demand, comparable salaries, conversion and durations, rating distributions, lazy tabs and linked selection. See [ANALYTICS.md](ANALYTICS.md). |

[UI_LOCATORS.md](UI_LOCATORS.md) covers view IDs, shadow roots, native controls, virtualized tables, frame boundaries and canvas limitations. Main views reset on navigation. No URL-based deep links or draft recovery are promised.

### Automation Playground

Visit /playground in testing or development. Production excludes the page, browser proxy and backend playground route. There is no testing-only HTTP reset. Exercises include CSS, XPath on ordinary DOM, semantic locators, repeated cards, changing IDs, delayed insertion and replacement, hidden, covered, disabled and readonly targets, pointer and keyboard events, drag and drop, native dialogs, custom modal, nested frames, popup, uploads, sample download, nested open shadow roots, scrolling, storage, cookies, countdown and responsive content.

Browser fetches to /playground/network are available for interception. The proxy calls /api/v1/playground/response. Exercise status errors, empty and unexpected response shapes, delay, retry and pagination. Normal dashboard and editor API calls originate in Python and are invisible to browser HTTP interception. Reset page clears only the playground's local, session and cookie values and reloads the document.

## Remaining limits

- Only Chrome was manually exercised in Batch J. Different engines, assistive technology, high zoom, large data sets, production HTTPS and proxy behavior still need dedicated review.
- Desktop is primary. Tables scroll horizontally. Long content, calendar toolbars and chart legends may require scrolling or extra space. The native account pages and the Bokeh app have different navigation lifecycles.
- Single frontend process, process-local throttles, one shared SQLite file per environment and a live clock constrain isolation. There is no automatic per-worker environment or frozen clock. Transfers are buffered in memory. Calendar saves lack optimistic version checks.
- Password recovery, email verification, production deployment and Stage III work remain outside scope. No known missing core Stage I workflow blocks the first representative tests. See [DEVELOPMENT_STATUS.md](DEVELOPMENT_STATUS.md) for actual verification coverage.
