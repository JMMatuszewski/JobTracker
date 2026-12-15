# Authentication and security (Stage I, Batch I)

## Request flow

1. Open the configured frontend origin. The Bokeh AuthProvider sends signed-out visitors to /account/login. Tornado serves native login, registration, password and logout confirmation forms on that origin. Passwords travel in POST bodies. The forms have no scripts and never populate Bokeh models. A password is necessarily present in its native input while typing.
2. Tornado calls private FastAPI endpoints asynchronously. FastAPI alone checks credentials, issues and validates tokens, authorizes requests and owns session rows. Login returns two HttpOnly cookies to the server-side client and an absolute expiry. Only the refresh token SHA-256 digest is persisted. The frontend stores the credential pair in process memory under a new random 48-byte handle.
3. The browser receives only the opaque bridge handle. The provider attaches the matching object to the server request. Bokeh excludes all request headers and cookies from its signed bootstrap token. Client-provided session IDs and query arguments are rejected. The WebSocket requires the exact origin, a valid handle and a document ID issued for that handle. The separate Bokeh protocol token is visible to the browser and cannot authenticate API calls.
4. After DocumentReady the document obtains /users/me through its own HTTPX client before loading private views. Each document closes its client on destruction. Tabs with the same handle share credential state and one asyncio lock. No HTTPX cookie jar is shared. The frontend never queries SQLite.

## Cookies and expiry

The environment-specific browser cookie is host-only, HttpOnly, SameSite Strict and scoped to / for the document, WebSocket and forms. Production adds Secure and the __Host- prefix. Local HTTP works in development and testing. Ports do not isolate cookies. Use a dedicated hostname and separate environments.

Without remember me the browser cookie has no persistent expiry. Browser session restoration can restore session cookies depending on browser settings. With remember me, Max-Age is the remaining absolute lifetime. Reloads and new tabs work while the bridge and backend session remain live. Frontend restart drops the map and requires login even for remembered browsers. Never run multiple independent Bokeh workers behind this design. Inaccessible backend sessions may remain listed until expiry or revocation, including after a frontend restart, lost cookie or replacement login. Expired bridge entries are swept every minute.

Internal access and refresh cookies use the API prefix and its /auth subtree respectively, with matching deletion paths. Both inherit the stored remember_me flag. Defaults are ACCESS_TOKEN_EXPIRE_MINUTES=30 and REFRESH_TOKEN_EXPIRE_DAYS=7. Optional positive ACCESS_SECONDS and SESSION_SECONDS override those settings at login for short manual runs. Restart services after changing configuration. Refresh never extends the session deadline.

## Validation, rotation and revocation

FastAPI pins HS256 and requires issuer scoped to environment, API audience, issued-at, expiry, token ID, access type, subject and session UUID. Each protected call checks the database session, owner and active account. The frontend handles 401 by refreshing once and retrying once. It serializes calls per login including logout, so slow transfers can delay another tab. Connection failures keep credentials for retry. A lost response after committed rotation can require login.

SQLite conditionally updates the live row matching the old digest under a writer lock. The transaction replaces the digest with a fresh 48-byte random token's hash. Duplicate or replayed tokens return 401 without revoking the winner. There is no replay grace period or token-family tracking. A stolen current token can win the race. Revocation is the recovery mechanism.

The Profile session table shows UTC timestamps, state, current row, user agent and peer address. Device information is advisory. Normal requests update activity at most every five minutes. Rotation records activity too. Open documents check /users/me every 30 seconds, so activity includes background traffic. Busy, suspended or disconnected tabs can display stale content until the next check or interaction. Already delivered data cannot be recalled.

Confirm Logout to revoke this login. If FastAPI is unreachable the bridge discards local credentials and reports unconfirmed revocation. Individual and all-other revocations require UI confirmation. Password changes revoke every session including the current one. Deactivation revokes all sessions in the same commit and reactivation leaves them revoked. Rejected sessions lose local credentials and private views. A fresh login is required. Requests already authorized before revocation can finish.

## Identity and permissions

Usernames are trimmed, lowercased and restricted to 3-30 ASCII letters, numbers, dots, underscores or hyphens. Email uses EmailStr validation and lowercase storage. Existing SQLite NOCASE unique constraints cover ASCII. Internationalized addresses do not have full Unicode case-fold uniqueness. Duplicates return generic 409. Registration and password replacement require matching confirmation and 12-256 characters. Argon2 hashes are upgraded on successful authentication when supported. Recovery and email verification remain deferred.

Login uses a dummy hash for unknown identifiers and verifies passwords for inactive accounts. Failure messages are generic. A locked in-memory sliding window counts failures and in-flight attempts by normalized identifier and peer. Defaults are LOGIN_ACCOUNT_LIMIT=8 and LOGIN_IP_LIMIT=40 over LOGIN_WINDOW_SECONDS=300. Success releases its reservation. Blocked requests return 429 with Retry-After and do not extend the window. Username and email are separate identifiers. Workers and restarts have independent counters. Registration has no application throttle. Apply edge limits before production.

The launcher disables Uvicorn proxy headers. Tornado signs its socket peer address for the API using a domain-separated HMAC. Other clients use the API socket peer. Arbitrary forwarded addresses are ignored. Behind a reverse proxy the proxy address shares a quota. Apply client IP controls at that trusted edge.

Offers, history, bulk selection, CSV, recruitment, attachments, dashboard and analytics remain owner-scoped for every role. Shared companies and technologies are dictionaries. Administrators manage activation and technology creation. Missing authentication returns 401, forbidden administrative operations 403 and foreign private objects 404. Health and readiness are public. Production excludes documentation routes and the playground. Seed/reset remain offline testing-only operations.

## Browser boundary and deployment

Native POST handlers require exact Origin and Host. WebSocket mutations rely on the same origin check during upgrade and the document binding. FastAPI rejects browser mutation headers and requires X-JobTracker: api on every unsafe method, including login and refresh. Direct HTTP clients must supply that header and retain their own cookies. Interactive browser API documentation cannot submit mutations. No credentialed CORS is enabled. Same-origin script injection could still act as the user.

Set PUBLIC_ORIGIN to the external HTTPS origin without a trailing slash in production. Preserve Host, Origin and WebSocket upgrade headers. Terminate TLS at a trusted proxy, enforce HTTPS and HSTS, cap request sizes and keep FastAPI on private loopback. The internal HTTP transport assumes a trusted host. Use distinct strong secrets per environment. Protect logs, disable request body/header capture and avoid debug tracing. Validation responses omit raw input and exception context. SQL parameters are hidden.

See [OWASP CSRF guidance](https://cheatsheetseries.owasp.org/cheatsheets/Cross-Site_Request_Forgery_Prevention_Cheat_Sheet.html) for origin verification and [MDN Set-Cookie](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Set-Cookie) for browser persistence.

## Migration and manual use

Revision 91dc120abef1 adds remember_me with a false default. No user or session rows are deleted. Previous JWTs lack required claims. Existing live refresh credentials can rotate with session-cookie semantics. Pre-upgrade documents have no bridge mapping and require a new login. Downgrade drops the preference. Stop older processes before migrating.

From the repository root in PowerShell, use the testing database only.

```powershell
$env:ENVIRONMENT = "testing"
uv run alembic upgrade head
uv run alembic check
uv run python run.py
```

Open http://127.0.0.1:5006/ with default settings. No seed or reset is needed. Stable data-testid values include login-username, login-password, remember-me, login-submit, register, register-username, register-email, register-password, register-confirmation, register-submit, auth-error, session-expired, logout, logout-submit, manage-sessions, sessions-table, current-session, revoke-session, revoke-all-other-sessions and confirm-revocation.
