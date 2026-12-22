# Development status

## Phase II.7 complete (2026-12-22)

The working tree includes sequential Chromium smoke, authentication, navigation, offer and Playground exercises. On Windows in testing, `uv run --no-sync pytest --import-mode=importlib -n 0` with browser recording disabled passed 109 tests in 38.40 seconds with one PytestRemovedIn10Warning concerning base_url. Both ports accepted exclusive binds on follow-up and no application process remained.

### Pre-publication corrections (2026-12-22)

Default pytest collection now uses importlib. Removing duplicate navigation coverage reduced the suite from 109 to 108 tests. Offer tests verify the initial records before filtering and check the saved title and company together after returning from Dashboard.

On Windows, all 108 tests passed in 36.62 seconds with one PytestRemovedIn10Warning concerning base_url. The sequential run used the default import mode, Chromium and one authorized testing reset. Development and production database and attachment metadata matched before and after the run. No application processes remained and both ports accepted exclusive binds. Earlier batch notes below are historical.

## Phase II.7.5.6 Step F (2026-12-22)

Verified Windows testing-mode startup, teardown, repeated Playwright runs, intentional failure cleanup and occupied-port protection. A simulated frontend startup failure and forced launcher exit also released both ports. The launcher owns a Windows Job Object and handles shutdown signals. Linux execution remains unverified. Pytest reports a deprecation warning for the base_url fixture.

Batch A: tracking models and migration, authentication/profile/session/admin endpoints, offer CRUD/history/dictionaries, recruitment CRUD/history/attachment upload/download, basic analytics and controlled network endpoint. Backend security hardening, repository/service extraction, advanced analytics, CSV/bulk operations, attachment cleanup and deterministic seed/reset remain pending. Do not deploy to production.

Batch B: initial Bokeh interface for login/registration, dashboard, offer CRUD/history/duplicate/restore, recruitment CRUD, analytics count charts, profile/password/session management and administration. Per-document asynchronous HTTPX cookie jar; login is scoped to the Bokeh session, not persistent across browser reloads. Remember-me is passed to the backend but browser persistence is not implemented. Complex list fields use JSON text inputs. FullCalendar, attachment UI, autocomplete, advanced charts, polished layout, bulk operations, browser authentication integration and playground remain pending. Syntax compilation and initial Bokeh document construction passed in sandbox Bokeh 3.8.2; live API integration and Ruff were not verified (Ruff unavailable). No automated tests added.

Batch C: standalone same-origin HTML playground served by Bokeh/Tornado, with browser-originated network requests proxied to controlled FastAPI endpoint. Disabled in production. Includes locators, dynamic DOM, actionability, mouse/keyboard, dialogs, frames, popup, files, shadow DOM, scrolling, storage, countdown and responsive exercises. Reset clears only playground browser storage. Database seed/reset, FullCalendar, main application visual polish and previously listed backend/frontend gaps remain pending. No automated tests added. Recruitment upload B008 fix is a manual one-line annotation change described in delivery instructions.

Batch D (partial completion): structured offer/event editors, repeatable contract rows, dropdowns and checkbox groups, title/company search, status and availability filters, dashboard styling, salary midpoint statistics grouped by compatible units. No schema changes. Syntax and editor construction checked with Bokeh 3.8.2; live integration and Ruff not verified. FullCalendar, bulk/CSV, browser authentication persistence and hardening, deterministic seed/reset, attachment UI, remaining analytics and broader visual polish remain pending. Do not deploy to production. No automated tests added.

Batch E: offline testing-only transactional seed/reset, fixed synthetic IDs, optional current-date anchor, migration-head readiness and launcher readiness gate. See TEST_DATA.md. No HTTP reset, attachment file cleanup, parallel isolation or frozen application clock yet. Existing security and feature gaps remain. No automated tests added.

## Stage I stability verification (2026-12-14)

The offer editor uses SessionAPI for POST and PUT. Earlier raw response diagnostics in the separate APIClient could not capture these failures. Unchanged three-field editor input returned 201 in testing. A single space in publication_date, expiration_date or experience_years reproduced 422. Historical browser requests lack field details, so their precise trigger remains unconfirmed.

The shared offer/event editor trims single-line inputs and contract amounts before nullable conversion. Both HTTPX clients now share safe error reporting with field labels, status and request context. Session cookies and refresh remain per document. Duplicate offer URLs now return 409 at flush. Backend schema and migrations are unchanged.

Manual Bokeh and HTTPX smoke checks against FastAPI in process using testing.db passed for minimal and populated creation, editing and clearing fields, invalid URL/date feedback, duplicate URL conflict and retry in the same document. Browser interaction and live server transport remain unverified. No reset or automated tests. Ruff formatting and checks passed.

## Batch F - recruitment management (2026-12-14)

Implemented local FullCalendar month/week/day navigation, status colors and legend, selection, drag and resize, synchronized table and editor, readable offer choices, Warsaw time controls, confirmed overlap warnings, times-only updates, event history and private attachment management. The testing reset now cleans generated testing attachments after commit. See ARCHITECTURE.md for dependency versions, ownership, file consistency and session limitations.

Run from PowerShell in the existing migrated checkout after stopping any older launcher.

```powershell
$env:ENVIRONMENT = "testing"
uv run python run.py
```

No new migration, npm setup or reseed is required. In Recruitment, select an event to edit it or open History or Attachments. Use the date of the seed anchor if the current month has no events.

Manual Chrome verification against separate testing servers covered login, Dashboard, Job offers navigation, seeded table/calendar records, view and date navigation, creation from a slot and from Table, editing, drag, resize, reload persistence, overlap rollback/cancel/confirmation, history, file upload/download/deletion, oversize feedback, event cleanup, page re-entry and logout. Temporary smoke events and attachments were removed. Live HTTP checks covered invalid intervals, overlap on create, oversized upload, multiple files, filename handling and cross-user isolation. Manual Python checks covered Warsaw gap and fold conversion. The destructive reset and filesystem failure paths were not exercised. No automated tests added. Stage I remains in progress.

## Batch G - offer management

Implemented authenticated CSV export for all, filtered, selected and deleted offers. Added template download, preview, strict and skip-invalid imports, confirmation, row errors and result counts. See [CSV_FORMAT.md](CSV_FORMAT.md). Added page-scoped checkbox selection, atomic bulk changes, destructive confirmations, SQL filters and pagination, cached autocomplete and searchable recruitment offer selection. The Batch F startup commands still apply. No migration, additional dependency, reset or reseed is required.

Manual Chrome checks with separate testing servers covered login, Dashboard, Analytics, Job offers, selected CSV and template downloads, minimal import preview/confirmation, client limits, autocomplete, single-offer create/edit, multiple selection, pagination, sorting, filtered soft delete/restore, recruitment calendar, attachment panel and logout. Live HTTP checks covered full transfers and quoting, strict/skip modes, invalid data and limits, ownership, cross-page export, bulk history, availability and attachment preservation/cleanup. In-process checks covered dictionary rollback and normalization, private location isolation, duplicate revalidation and calculated expiration versus stored CSV availability.

Temporary offers and associated recruitment data were removed. The testing database was not reset. No automated tests were added. Large exports are buffered and database or filesystem failure injection was not performed. Stage I remains in progress.

## Batch H - advanced analytics and interactive dashboards

Implemented clickable dashboard metrics, attention lists and activity, global analytics filters, market and technology comparisons, unit-specific salary distributions and trends, historical stage attainment, application conversions and durations, rating distributions and grouped outcomes. See [ANALYTICS.md](ANALYTICS.md) for semantics and [TEST_DATA.md](TEST_DATA.md) for the optional testing profile. Existing Batch F startup commands apply. No new dependencies, migrations, reset or reseed are required.

Manual Chrome verification against separate testing servers covered dashboard counts and navigation to offers and upcoming events, market comparisons and legend toggling, histogram and box rendering, salary hover and linked table selection, trends, recruitment and rating tabs, single and empty cohorts, repeated filter application and clearing, CSV page, calendar and logout. A repeated-query failure from SQLAlchemy column identity was fixed and the filter cycle verified again. HTTP checks included CSV preview/import/export, bulk status updates, status history, deletion and cross-user isolation.

The optional analytics extension was exercised in a testing transaction and rolled back. Numerical checks covered comparable groups, incomplete ranges, monthly trends, repeated applications, observed outcomes and eligible durations. The temporary live smoke offer was deleted. No database reset or automated tests. Browser checks were limited to Chrome. Large-scale performance remains unmeasured. Stage I continues.


## Batch I - authentication hardening (2026-12-15)

Stage I continues. Implemented the browser bridge, persistent remember-me choice, strict JWT checks, atomic rotation, login throttling, password upgrades, origin checks, redacted errors and confirmed session management. See [AUTHENTICATION.md](AUTHENTICATION.md) for startup commands, identifiers and deployment constraints. Revision 91dc120abef1 passed upgrade, downgrade, re-upgrade and Alembic consistency checks in testing. No new dependencies, reset or automated tests.

Manual headless Chrome checks covered invalid registration and duplicates, invalid login, throttling and recovery, login with and without persistence, cookie attributes, storage inspection, reloads, concurrent tabs, independent contexts, session list, revoke others, revoked reload, expiration, password change, logout and navigation through offers, recruitment and analytics. The initial revoked reload could leave a blank document. Waiting for DocumentReady fixed the issue and the repeat check passed.

Live testing HTTP checks covered synthetic registration, normalization, login, malformed inputs, profile, access expiry, competing refreshes, replay, absolute expiry, individual and all-other revocation, password replacement, logout, activation changes, admin and owner boundaries, rejected origins, dashboard and analytics, offer creation, CSV template/export/preview, recruitment, attachment upload/download/removal and bulk deletion. Sample credentials were absent from inspected testing logs. Temporary records were removed. Ruff format, lint and git diff checks passed.

Still unverified are browser process restoration, non-Chrome clients, production HTTPS and proxy behavior, multi-worker operation, backend outage handling and exhaustive regression coverage of earlier features. Review the single-process bridge and process-local limits before deployment.

## Batch J - Stage I implementation complete (2026-12-15)

Ready for the user's sequential Stage II exercises. This entry supersedes earlier UI and browser persistence gaps. See [STAGE_II_READINESS.md](STAGE_II_READINESS.md) and [UI_LOCATORS.md](UI_LOCATORS.md). No new dependencies, migrations, tests, fixtures or resets. The backend contract and analytics calculations are unchanged.

Implemented a shared Bokeh theme, active section and identity, responsive toolbars, table sizing, selection-dependent controls, grouped editors, column visibility, synchronized calendar selection, clearer account forms and confirmation controls. Added a changing-ID exercise and repaired nested iframe click escaping. Retained the playground's deliberate delays and replacement behavior.

Manual headless Chrome verification with live testing servers covered registration, persistent login, reload, logout, session revocation, admin navigation and deactivation of a disposable account, dashboard drill-down, offer validation retry, creation, edit, duplication, search, sort, navigation to page two, column toggling, single and multi-selection states, bulk trash, restore and permanent deletion. Chrome downloaded a CSV and confirmed a ten-row import. Recruitment checks covered event creation and editing, table selection, FullCalendar week drag and resize with persisted times, overlap warning and cancellation, attachment upload, download and deletion. Analytics checks covered empty results, filter changes, all tabs and linked salary selection.

Viewport samples covered 1920 x 1080, 1366 x 768, 1024 x 768 and 390 x 844. The narrow column chooser overflow and paired chart compression were corrected and rechecked. Keyboard checks included visible focus, Tab, Space and Enter. Playground checks included delayed and replaced nodes, actionability changes, nested shadow roots, custom modal focus, inner iframe clicks, popup, keyboard input, scrolling, upload and download, delayed pagination, 429 response, storage, countdown and reset. A standalone testing frontend pointed at an unavailable backend returned a retryable login error.

Live HTTP checks included regular-user admin rejection, admin rejection on foreign offer, event history and selected export, session revocation, activation recovery and persisted offer and event changes. Verified launcher startup, shutdown and testing migration consistency. Temporary testing users, company, offers, event, file and associated sessions were removed. Ruff format, lint and git diff checks passed.

Production exclusions, seed and reset safeguards were inspected only. No destructive reseed, production launch, cross-browser suite, full accessibility audit, native playground dialog sweep, interception suite, large dataset or mid-write outage exercise. Historical Batch I deployment limitations remain.
