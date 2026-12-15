from collections.abc import Awaitable, Callable
from html import escape
from secrets import token_urlsafe
from time import time

from bokeh.server.auth_provider import AuthProvider
from bokeh.util.token import get_session_id
from tornado.web import HTTPError, RequestHandler

from backend.core.config import Environment, get_settings
from frontend.api.exceptions import APIError, APIResponseError
from frontend.api.session import Credentials, SessionAPI
from shared.bridge import peer_signature

settings = get_settings()
secure = settings.environment == Environment.PRODUCTION
cookie = ("__Host-" if secure else "") + "jt_" + settings.environment.value
sessions: dict[str, Credentials] = {}


def purge() -> None:
    for key, state in list(sessions.items()):
        if not state.valid:
            state.clear()
            del sessions[key]


def lookup(handler: RequestHandler) -> Credentials | None:
    state = sessions.get(handler.get_cookie(cookie, ""))
    return state if state and state.valid else None


async def authenticate(handler: RequestHandler) -> str | None:
    request = handler.request
    handler.set_header("Cache-Control", "no-store")
    handler.set_header("X-Frame-Options", "DENY")
    if handler.request.host.lower() != settings.origin.split("://", 1)[1].lower():
        raise HTTPError(403)
    if request.arguments or request.headers.get("Bokeh-Session-Id"):
        raise HTTPError(403)
    state = lookup(handler)
    if (
        request.path.rstrip("/").endswith("/ws")
        or request.headers.get("Upgrade", "").lower() == "websocket"
    ):
        if not state or request.headers.get("Origin") != settings.origin:
            raise HTTPError(403)
        protocols = request.headers.get("Sec-WebSocket-Protocol", "").split(",")
        try:
            sid = get_session_id(protocols[1].strip())
            if not isinstance(sid, str):
                raise HTTPError(403)
        except Exception:
            raise HTTPError(403) from None
        if sid not in state.documents:
            raise HTTPError(403)
    if not state:
        return None
    request.jobtracker = state
    return "authenticated"


class BrowserAuth(AuthProvider):
    @property
    def get_user_async(self) -> Callable[[RequestHandler], Awaitable[str | None]]:
        return authenticate

    @property
    def login_url(self) -> str:
        return "/account/login"


class Account(RequestHandler):
    def set_default_headers(self) -> None:
        self.set_header("Cache-Control", "no-store")
        self.set_header(
            "Content-Security-Policy",
            "default-src 'none'; form-action 'self'; frame-ancestors 'none'; style-src 'unsafe-inline'",
        )
        self.set_header("Referrer-Policy", "same-origin")

    def get(self, action: str) -> None:
        if action == "expired" or (
            action == "login" and self.get_cookie(cookie) and not lookup(self)
        ):
            if not lookup(self):
                self.clear_cookie(cookie, secure=secure, httponly=True, samesite="Strict")
            self.render_form("login", "Session expired or revoked. Please sign in again.", True)
        elif action == "registered":
            self.render_form("login", "Account created. Please sign in.", registered=True)
        else:
            self.render_form(action)

    def render_form(
        self, action: str, message: str = "", expired: bool = False, *, registered: bool = False
    ) -> None:
        title = {
            "login": "Login",
            "register": "Create account",
            "password": "Change password",
            "logout": "Confirm logout",
        }[action]
        fields = []

        def add(name: str, label: str, kind: str = "text", autocomplete: str = "off") -> None:
            key = f"{action}-{name.replace('_', '-')}"
            fields.append(
                f'<label>{label}<input id="{key}" data-testid="{key}" name="{name}" type="{kind}" autocomplete="{autocomplete}" required></label>'
            )

        if action in ("login", "register"):
            add(
                "username",
                "Username or email" if action == "login" else "Username",
                "text",
                "username",
            )
        if action == "register":
            add("email", "Email", "email", "email")
        if action == "password":
            add("current_password", "Current password", "password", "current-password")
        if action == "login":
            add("password", "Password", "password", "current-password")
            fields.append(
                '<label><input id="remember-me" data-testid="remember-me" name="remember_me" type="checkbox"> Remember me</label>'
            )
        if action in ("register", "password"):
            add("password", "New password (12 to 256 characters)", "password", "new-password")
            add("confirmation", "Confirm password", "password", "new-password")
        if action == "password":
            fields.append("This signs you out on all devices.")
        link = {
            "login": '<a data-testid="register" href="/account/register">Register</a>',
            "register": '<a data-testid="back-to-login" href="/account/login">Back to login</a>',
        }.get(action, '<a data-testid="cancel" href="/">Cancel</a>')
        key = "session-expired" if expired else "registered" if registered else "auth-error"
        self.write(f"""<!doctype html><html lang="en"><meta charset="utf-8"><title>JobTracker | {title}</title>
        <meta name="viewport" content="width=device-width,initial-scale=1">
        <style>*{{box-sizing:border-box}}html{{background:#f4f7fa}}body{{font:15px/1.5 system-ui;color:#15344e;margin:7vh auto;max-width:29rem;padding:14px}}
        main{{padding:22px 26px;background:white;border-radius:12px;border:1px solid #d5e0ea}}
        h1{{margin:0 0 16px;font-size:21px}}h2{{margin:0 0 18px;font-size:25px}}
        label,button,input:not([type=checkbox]){{display:block;margin:8px 0 15px}}
        input,button{{font:inherit;padding:10px;border:1px solid #aebfce;border-radius:6px}}
        input:not([type=checkbox]),button{{width:100%}}input{{accent-color:#08675f}}
        button{{cursor:pointer;background:#08675f;color:white;font-weight:600;border:0}}
        a{{color:#075e74;font-weight:600}}:focus-visible{{outline:3px solid #1476bd;outline-offset:2px}}
        [role=alert]:not(:empty){{color:#8e2033;background:#ffedef;border-radius:6px;padding:10px}}
        [role=status]{{color:#08675f}}</style><h1>JobTracker</h1><main data-testid="page-{action}"><h2>{title}</h2>
        <div role="{"status" if registered else "alert"}" data-testid="{key}">{escape(message)}</div>
        <form method="post" action="/account/{action}">{"".join(fields)}
        <button data-testid="{action}-submit">{title}</button></form>{link}</main></html>""")

    async def post(self, action: str) -> None:
        if self.request.host.lower() != settings.origin.split("://", 1)[1].lower():
            raise HTTPError(403)
        if self.request.headers.get("Origin") != settings.origin or action in (
            "registered",
            "expired",
        ):
            raise HTTPError(403)
        state = lookup(self)
        if action in ("password", "logout") and not state:
            self.redirect("/account/expired", status=303)
            return
        api = SessionAPI(state if action in ("password", "logout") else None)
        try:
            if len(self.request.body) > 16384:
                raise HTTPError(413)
            payload = {
                key: self.request.body_arguments[key][-1].decode("utf-8")
                for key in ("username", "email", "current_password", "password", "confirmation")
                if key in self.request.body_arguments
            }
            if action == "login":
                payload["remember_me"] = "remember_me" in self.request.body_arguments
            peer = self.request.remote_ip
            response = await api.response(
                "POST",
                "users/me/password" if action == "password" else f"auth/{action}",
                json=payload,
                headers={
                    "User-Agent": self.request.headers.get("User-Agent", "")[:512]
                    .encode("ascii", "replace")
                    .decode(),
                    "X-JT-Peer": peer,
                    "X-JT-Signature": peer_signature(peer),
                }
                if not api.credentials
                else {},
            )
        except UnicodeDecodeError:
            # Tornado's decode_argument error includes the first bytes of the input.
            raise HTTPError(400) from None
        except APIError as exc:
            if action == "logout":
                self.forget(state)
                self.render_form(
                    "login", "Signed out locally. Server revocation could not be confirmed."
                )
            elif (
                isinstance(exc, APIResponseError)
                and exc.status_code == 401
                and action == "password"
            ):
                self.redirect("/account/expired", status=303)
            else:
                self.render_form(action, str(exc))
            return
        finally:
            await api.client.aclose()
        if action == "login":
            if state:
                self.forget(state)
            handle = token_urlsafe(48)
            expires = float(response.headers["X-Session-Expires"])
            sessions[handle] = Credentials(
                response.cookies["jt_access"], response.cookies["jt_refresh"], expires
            )
            self.set_cookie(
                cookie,
                handle,
                path="/",
                secure=secure,
                httponly=True,
                samesite="Strict",
                max_age=max(1, int(expires - time())) if payload["remember_me"] else None,
            )
            self.redirect("/", status=303)
        elif action == "register":
            self.redirect("/account/registered", status=303)
        else:
            self.forget(state)
            self.redirect("/account/login", status=303)

    def forget(self, state: Credentials | None) -> None:
        if state:
            state.clear()
        sessions.pop(self.get_cookie(cookie, ""), None)
        self.clear_cookie(cookie, secure=secure, httponly=True, samesite="Strict")
