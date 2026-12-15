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
            self.render_form("login", "Account created. Please sign in.")
        else:
            self.render_form(action)

    def render_form(self, action: str, message: str = "", expired: bool = False) -> None:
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
            "register": '<a href="/account/login">Back to login</a>',
        }.get(action, '<a href="/">Cancel</a>')
        key = "session-expired" if expired else "auth-error"
        self.write(f"""<!doctype html><meta charset="utf-8"><title>JobTracker | {title}</title>
        <style>body{{font:16px system-ui;color:#17334b;margin:6vh auto;max-width:26rem;padding:1rem}}
        label,button,input:not([type=checkbox]){{display:block;margin:10px 0}}
        input,button{{font:inherit;padding:.45rem}}input:not([type=checkbox]){{width:95%}}
        button{{background:#17334b;color:white;border:0;border-radius:4px;padding:.6rem 1rem}}
        [role=alert]{{color:#983220}}</style><h1>JobTracker</h1><h2>{title}</h2>
        <div role="alert" data-testid="{key}">{escape(message)}</div>
        <form method="post" action="/account/{action}">{"".join(fields)}
        <button data-testid="{action}-submit">{title}</button></form>{link}""")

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
