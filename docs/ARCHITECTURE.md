# Architecture
Python 3.14, uv, Ruff, FastAPI port 8000, Bokeh server port 5006, HTTPX REST /api/v1, SQLAlchemy synchronous per-request sessions, SQLite with foreign keys, Alembic, Pydantic, pandas/NumPy, FullCalendar. Separate development/testing/production databases. UTCDateTime stores naive UTC and restores aware UTC. User ID integer, session UUID, Argon2 passwords, hashed random refresh credentials, JWT access cookie. Production requires HTTPS. Frontend per-session state, no direct database access. Target layering: endpoints, schemas, repositories, services, models. Current batch has some service logic in endpoints; extract later. Browser-originated playground requests for Playwright interception. No test endpoints in production or development.

## Batch F recruitment

Bokeh serves only the calendar assets under `/calendar/`. The standalone distribution of FullCalendar 6.1.22, @fullcalendar/luxon3 6.1.22 and Luxon 3.7.2 are checked into `frontend/calendar/vendor` with their MIT licenses. They come from the corresponding npm release archives (index.global.min.js for both FullCalendar packages and build/global/luxon.min.js for Luxon). Update both FullCalendar packages together. No npm installation, CDN or asset build is needed at runtime.

The recruitment page uses one same-origin iframe to isolate FullCalendar styles and lifecycle. A per-mount Bokeh model name in the fragment selects the channel in the current document. Model tags carry event display data and actions. The frame destroys the calendar on pagehide. Replacing the frame uses a fresh channel because Bokeh can briefly retain the previous model during a layout update. Calendar, Table and editor share the same records, active offer choices and per-document asynchronous SessionAPI. The browser receives no backend authentication credentials. All writes are authorized by FastAPI.

The UI uses Europe/Warsaw through Luxon and Python zoneinfo. Date and clock units are independent controls to avoid browser timezone shifts. Spring gaps fail a UTC round trip and the repeated autumn hour offers a first or second occurrence. Storage remains UTC. Empty month cells default to 09:00 for one hour. Select a timed range in week or day view for a different duration.

GET `/recruitment/offers` returns the user's active offer choices. POST, PUT and PATCH `/recruitment/{eid}/times` use the same overlap rule for visible offers. Cancelled and missed events and the edited ID are excluded. Strict inequalities allow adjacent events. A 409 warning permits a retry with `confirm_overlap=true`. The client reverts drag/resize immediately and displays new times only after a successful write and reload. The document allows one request at a time. Independent sessions do not have optimistic version checks. History stores the resulting snapshot and previous times in the existing JSON column. Scheduling does not modify job application status.

## Private attachments

Only FastAPI accesses `data/uploads/<environment>`. Storage uses exclusive random UUID keys and sanitized download names. Both event ownership and attachment membership are checked. The upload frame checks the 10 MiB limit before base64 transfer over Bokeh's WebSocket. FastAPI enforces the limit independently. SessionAPI sends multipart uploads and fetches authenticated bytes for a temporary browser Blob download. Files are buffered in memory. Do not mount the upload tree as static content.

Failed writes or commits trigger cleanup. Attachment, event and permanent offer deletion remove files after committing metadata changes. Soft deletion preserves files for restore. Missing content returns 404 and the metadata can still be deleted. SQLite and the filesystem cannot commit atomically. Crashes, concurrent operations or filesystem errors can leave orphan files. Inspect cleanup warnings and reconcile private storage against attachment keys before manual maintenance.

## Batch G - job offers

The Job offers page owns filters, page selection, CSV actions and the editor. Its Bokeh callbacks use the per-document SessionAPI and the existing asynchronous request runner. The same upload frame checks the appropriate file size for CSV and attachments. A shared browser Blob download channel receives authenticated bytes. The browser never needs the API cookie jar. File contents, previews and download buffers are held in memory.

Static routes under /api/v1/job-offers are registered before the offer ID routes. GET on the collection preserves the list response for existing callers. With `paged=true`, the result contains items and total. POST /export accepts filters and optional explicit IDs. GET /template returns only headers. POST /import takes a multipart file, defaults to preview and accepts `confirm=true` and `mode=strict` or `mode=skip`. See [CSV_FORMAT.md](CSV_FORMAT.md) for the transfer contract.

The table and export share the SQL query in offer_queries.py. Search and location use substring matching. Category, seniority, arrangement, contract kind, status, availability and technology use exact choices. Technology includes required and optional entries. The SQLite fold_name function handles normalized Unicode case comparisons. Expired is calculated using the UTC date unless withdrawn. Sorting includes a database ID tie-breaker. SQL applies offsets and limits before serializing offers. Filtered export ignores pagination.

Selection is local to the current page. Search applies changes, and filter edits, pagination, sorting and reloads invalidate the previous selection. POST /bulk accepts explicit positive offer IDs and a single action. Ownership and the required deletion state of every ID are checked before changes. Only actual status transitions add history. Permanent deletion collects attachment keys before cascading deletes and cleans storage after commit.

The shared offer persistence service flushes without committing. Ordinary CRUD commits at the endpoint. Confirmed imports and bulk updates acquire a SQLite write transaction before checking current records. Strict imports commit once. Skip mode uses nested savepoints inside the outer transaction to isolate row constraint failures. Request cleanup rolls back unhandled failures. Shared validation messages exclude raw Pydantic inputs.

GET /suggestions loads shared company and technology dictionaries plus the current user's own locations, categories and seniorities. The page caches these lists and searches them locally with at most 12 visible matches. Recruitment independently searches its user-scoped offer choices. Bokeh controls have semantic names and data-testid attributes. Locate native completion options by visible text within the named control.

## Batch H - dashboard and analytics

GET /api/v1/analytics/dashboard returns user-scoped indicator counts, recent status changes and upcoming events. The offer list and filtered export use the same dashboard predicates through the optional focus parameter. GET /api/v1/recruitment accepts upcoming=true for the scheduled seven-day window.

GET /api/v1/analytics retains the legacy report fields. The Bokeh page sends include_offers=false to omit full records and retrieves autocomplete options through the existing suggestions endpoint. The API validates optional date bounds, date basis and rating values. CommonFilters and matching in offer_queries.py supply shared Batch G semantics. The analytics request cannot enable the deleted view.

Backend services separate SQL history milestones, cohort retrieval, dashboard aggregates, market demand, salary, recruitment performance and ratings. The dashboard does not build the statistical report. Bokeh uses per-document asynchronous SessionAPI requests. Filter controls and tab containers persist while the visible report section refreshes. Other sections are built on demand. Local group selectors work from the response without further HTTP calls. Related plots and tables share ColumnDataSource objects while independent aggregates keep separate selections. See [ANALYTICS.md](ANALYTICS.md) for calculation definitions.


## Batch I - browser authentication

[AUTHENTICATION.md](AUTHENTICATION.md) supersedes the earlier document-only cookie design. Same-origin Tornado forms and a Bokeh AuthProvider connect one HttpOnly browser handle to a process-local credential pair. Each document uses a private HTTPX client and shares the login's serialization lock. The initial authenticated load waits for DocumentReady. FastAPI owns identity, authorization, absolute expiry and atomic refresh rotation. Direct API mutations require the X-JobTracker header with value api. The launcher's frontend readiness probe uses /account/login. Deploy one frontend process and keep the API private.

## Batch J - presentation and view lifecycle

The account bridge serves script-free native forms. The Bokeh application uses one root, banner, navigation row, live notification and content column per document. frontend/components/ui.py provides the document theme, identifiers, wrapping toolbars, comparison panels, empty states and selection-dependent actions. Widget stylesheets reach the relevant shadow roots. The calendar and upload frames have their own stylesheets. Existing plot sources, statistics, ownership checks and credential transport are unchanged.

Navigation replaces the body and resets the scroll position. Entering a main view again starts fresh. Dashboard actions may supply a cohort or upcoming-event filter. Offer list filters, sort, page size and column choices survive editor and CSV round trips within that visit. An empty column choice restores Title. Changing query controls clears the result and selection until Search. Pages and reloads start unselected. Validation retains the editor while leaving it discards unsaved work. Analytics tabs load on demand and retain supported choices across filter refreshes within the visit.

Recruitment keeps the active event ID and view date across Table, Calendar and the editor until the event disappears or the user leaves the page. A selected event receives an outline and aria-current in the frame. The table enables actions for a single record. Event history and attachments return to the same editor. Calendar navigation and data reloads preserve the Warsaw display rules.

The asynchronous request runner marks the navigation and body busy and inert during work. The server also gates callbacks while busy and ignores disabled or detached shared buttons. Cleanup closes the document client. Confirmations are inline within Bokeh. The playground uses a separate native dialog. See [UI_LOCATORS.md](UI_LOCATORS.md).
