import asyncio
from html import escape

from bokeh.document import without_document_lock
from bokeh.events import DocumentReady
from bokeh.io import curdoc
from bokeh.layouts import column
from bokeh.models import (
    Button,
    ColumnDataSource,
    CustomJS,
    DataTable,
    Div,
    TableColumn,
    TextInput,
)

from backend.core.config import get_settings
from frontend.api.exceptions import APIError, APIResponseError
from frontend.api.session import SessionAPI
from frontend.components.ui import configure, identified, selection_actions, toolbar
from frontend.pages.analytics import analytics_page
from frontend.pages.dashboard import dashboard_page
from frontend.pages.offers import offers_page
from frontend.pages.recruitment import recruitment_page


def initialize() -> None:
    doc = curdoc()
    doc.title = "JobTracker"
    context = doc.session_context
    state = context.request.jobtracker
    state.documents.add(context.id)
    api = SessionAPI(state)
    configure(doc)
    message = Div(
        name="notification",
        sizing_mode="stretch_width",
        html_attributes={"role": "status", "aria-live": "polite", "data-testid": "notification"},
    )
    body = column(sizing_mode="stretch_width")
    body.js_on_change("children", CustomJS(code="window.scrollTo(0,0)"))
    navigation = toolbar(
        name="navigation",
        html_attributes={"role": "navigation", "aria-label": "Main", "data-testid": "navigation"},
    )
    banner = Div(
        sizing_mode="stretch_width",
        stylesheets=[
            """
    :host>div{width:100%} header{display:flex;align-items:center;gap:12px;flex-wrap:wrap;
    background:#15344e;color:white;border-radius:12px;padding:14px 20px;font:14px system-ui}
    h1{font-size:22px;letter-spacing:-.6px;margin:0 auto 0 0} a{color:white;font-weight:600}
    a:focus-visible{outline:3px solid #7ae3cf} span{overflow-wrap:anywhere}
    """
        ],
    )

    def identity():
        banner.text = f'<header><h1>JobTracker</h1><span data-testid="signed-in-user">{escape(user["username"])}</span><a data-testid="logout" href="/account/logout">Logout</a></header>'

    root = column(banner, navigation, message, body, sizing_mode="stretch_width")
    doc.add_root(root)
    user = {}
    busy = False

    def feedback(attr: str, old: str, new: str) -> None:
        kind = (
            "loading"
            if new == "Working..."
            else "success"
            if new in {"Done", "Event saved.", "Event deleted.", "Event rescheduled."}
            else "info"
            if new.startswith(("Cancelled.", "Apply the new filters", "Please wait"))
            else "error"
        )
        message.css_classes = ["notice", kind]

    message.on_change("text", feedback)

    def pending(value: bool) -> None:
        nonlocal busy
        busy = value
        for area in (body, navigation):
            attrs = dict(area.html_attributes)
            if value:
                attrs["inert"] = ""
            else:
                attrs.pop("inert", None)
            attrs["aria-busy"] = str(value).lower()
            area.html_attributes = attrs

    def run(action, success, failure=None):
        if busy:
            message.text = "Please wait for the current request."
            if failure:
                failure(RuntimeError)
            return
        pending(True)
        message.text = "Working..."

        @without_document_lock
        async def execute():
            try:
                result = await action()
            except Exception as exc:
                expired = isinstance(exc, APIResponseError) and exc.status_code == 401
                failure_type = type(exc)
                error = (
                    str(exc)
                    if isinstance(exc, APIError)
                    else "Unexpected application error. Please try again."
                )

                def finish_error():
                    pending(False)
                    if expired:
                        ended()
                        return
                    if not user:
                        show(button("Retry", lambda: request("GET", "users/me", signed_in)))
                    message.text = escape(error)
                    if failure:
                        failure(failure_type)

                doc.add_next_tick_callback(finish_error)
            else:

                def finish():
                    pending(False)
                    if not state.valid:
                        ended()
                        return
                    message.text = "Done"
                    try:
                        success(result)
                    except KeyError, IndexError, ValueError, TypeError, AttributeError:
                        message.text = "Unexpected response. Reload the page or try again."

                doc.add_next_tick_callback(finish)

        doc.add_next_tick_callback(execute)

    def button(label, callback, kind="default"):
        widget = Button(
            label=label,
            button_type=kind,
            name=label.lower().replace(" ", "_"),
            html_attributes={"data-testid": label.lower().replace(" ", "-")},
        )

        def invoke():
            if not busy and not widget.disabled and widget.document is doc:
                callback()

        widget.on_click(invoke)
        return widget

    def request(method, path, success, **kwargs):
        run(lambda: api.request(method, path, **kwargs), success)

    def show(*widgets):
        body.children = list(widgets)
        if not busy and message.text != "Done":
            message.text = "Done"

    def ended():
        user.clear()
        banner.text = ""
        navigation.children = []
        body.children = []
        message.text = '<a data-testid="session-expired" href="/account/login">Session ended. Sign in again.</a>'
        message.tags = ["ended"]

    message.js_on_change(
        "tags", CustomJS(code="if(cb_obj.tags[0]==='ended') location.replace('/account/expired')")
    )

    def signed_in(data):
        user.update(data)
        identity()
        navigation.children = [
            button("Dashboard", dashboard),
            button("Job offers", lambda: offers()),
            button("Recruitment", lambda: recruitment()),
            button("Analytics", analytics),
            button("Profile", profile),
        ]
        if get_settings().playground_enabled:
            navigation.children.append(
                Div(
                    text='<a data-testid="playground" href="/playground" target="_blank" rel="noopener">Automation Playground</a>'
                )
            )
        if user.get("is_admin"):
            navigation.children.append(button("Administration", administration))
        dashboard()

    def activate_page(key: str) -> None:
        body.children = []
        body.html_attributes = {"data-testid": "page-" + key.replace("_", "-")}
        doc.title = key.replace("_", " ").title() + " | JobTracker"
        for item in navigation.children:
            if isinstance(item, Button):
                active = item.name == key
                item.button_type = "primary" if active else "default"
                item.html_attributes = {
                    **item.html_attributes,
                    "aria-current": "page" if active else "false",
                }

    def table(records, fields):
        source = ColumnDataSource(
            {
                key: [
                    str(record.get(key) if record.get(key) is not None else "")
                    for record in records
                ]
                for key in fields
            }
        )
        widths = {
            "id": 62,
            "title": 240,
            "company": 186,
            "offer": 260,
            "user_agent": 310,
            "email": 220,
            "current": 90,
            "chance": 90,
            "start": 210,
            "end": 210,
        }
        widget = DataTable(
            sortable=True,
            autosize_mode="none",
            source=source,
            columns=[
                TableColumn(
                    field=key,
                    width=widths.get(key, 245 if key.endswith("_at") else 148),
                    title=key.replace("_", " ").title(),
                )
                for key in fields
            ],
            height=300,
            sizing_mode="stretch_width",
            selectable=True,
            index_position=None,
        )
        return source, widget

    def dashboard():
        activate_page("dashboard")
        request(
            "GET",
            "analytics/dashboard",
            lambda data: dashboard_page(data, show, offers, recruitment),
        )

    def offers(focus=""):
        activate_page("job_offers")
        offers_page(api, run, show, table, button, message, focus=focus)

    def recruitment(upcoming=False):
        activate_page("recruitment")
        recruitment_page(api, run, show, table, button, message, upcoming=upcoming)

    def analytics():
        activate_page("analytics")
        analytics_page(api, run, show, button, message)

    def profile():
        activate_page("profile")

        def render(data):
            user.update(data)
            identity()
            username = TextInput(
                **identified("profile_username"), title="Username", value=data["username"]
            )
            email = TextInput(**identified("profile_email"), title="Email", value=data["email"])
            show(
                Div(text="<h2>Profile</h2>"),
                username,
                email,
                button(
                    "Save profile",
                    lambda: request(
                        "PUT",
                        "users/me",
                        lambda _: profile(),
                        json={"username": username.value.strip(), "email": email.value.strip()},
                    ),
                ),
                Div(
                    text='<a data-testid="change-password" href="/account/password">Change password</a>'
                ),
                button("Manage sessions", sessions),
            )

        request("GET", "users/me", render)

    def sessions():
        def render(records):
            source, grid = table(
                records,
                [
                    "current",
                    "state",
                    "created_at",
                    "last_used_at",
                    "expires_at",
                    "revoked_at",
                    "user_agent",
                    "ip_address",
                ],
            )

            grid.name = "sessions"
            grid.html_attributes = {"data-testid": "sessions-table"}
            current = next((item for item in records if item["current"]), None)
            if not current:
                message.text = "The server did not identify this session. Please reload."
                return
            confirmation = toolbar(**identified("session_confirmation"))

            def confirm(sid: str):
                confirmation.children = [
                    Div(
                        text="Sign out all other sessions?"
                        if sid == "others"
                        else "Sign out the selected session?",
                        html_attributes={"role": "alert"},
                    ),
                    button(
                        "Confirm revocation",
                        lambda: request("DELETE", f"users/me/sessions/{sid}", lambda _: sessions()),
                        "danger",
                    ),
                    button("Cancel", sessions),
                ]

            def revoke():
                if len(source.selected.indices) != 1:
                    message.text = "Select one active session."
                    return
                item = records[source.selected.indices[0]]
                if item["current"] or item["state"] != "active":
                    message.text = "Select another active session. Use Logout for this session."
                    return
                confirm(item["id"])

            one = button("Revoke session", revoke, "danger")
            others = button("Revoke all other sessions", lambda: confirm("others"), "danger")

            def eligible(i: int) -> bool:
                return not records[i]["current"] and records[i]["state"] == "active"

            others.disabled = not any(eligible(i) for i in range(len(records)))
            selection_actions(
                source,
                [one],
                [],
                allowed=eligible,
                clear=lambda: setattr(confirmation, "children", []),
            )
            show(
                Div(
                    text="<h2>Sessions</h2>Times are shown in UTC. Select another active session to revoke it."
                ),
                button("Back to profile", profile),
                Div(
                    text=f'<strong data-testid="current-session">Current session started {escape(current["created_at"])}</strong>'
                ),
                grid,
                toolbar(one, others),
                confirmation,
            )

        request("GET", "users/me/sessions", render)

    def administration():
        activate_page("administration")

        def render(records):
            source, grid = table(records, ["id", "username", "email", "is_active", "is_admin"])
            grid.html_attributes = {"data-testid": "users-table"}
            confirmation = toolbar(**identified("activation_confirmation"))
            technology = TextInput(**identified("technology_name"), title="Technology name")

            def activate(active: bool, uid: int) -> None:
                if uid != user["id"]:
                    request(
                        "PATCH",
                        f"admin/users/{uid}",
                        lambda _: administration(),
                        params={"active": active},
                    )

            def ask():
                target = records[source.selected.indices[0]]
                confirmation.children = [
                    Div(text=f"Deactivate {escape(target['username'])} and revoke all sessions?"),
                    button("Confirm deactivation", lambda: activate(False, target["id"]), "danger"),
                    button("Cancel", lambda: setattr(confirmation, "children", [])),
                ]

            enable = button(
                "Activate", lambda: activate(True, records[source.selected.indices[0]]["id"])
            )
            disable = button("Deactivate", ask, "danger")
            for control, active in [(enable, False), (disable, True)]:
                selection_actions(
                    source,
                    [control],
                    [],
                    allowed=lambda i, expected=active: (
                        records[i]["id"] != user["id"] and records[i]["is_active"] == expected
                    ),
                    clear=lambda: setattr(confirmation, "children", []),
                )
            show(
                Div(text="<h2>Administration</h2>"),
                grid,
                toolbar(enable, disable),
                confirmation,
                Div(text="<h3>Technology dictionary</h3>"),
                technology,
                button(
                    "Add technology",
                    lambda: request(
                        "POST",
                        "admin/technologies",
                        lambda _: administration(),
                        params={"name": technology.value.strip()},
                    ),
                ),
            )

        request("GET", "admin/users", render)

    async def check_session():
        if busy or not user:
            return
        try:
            await api.request("GET", "users/me")
        except APIResponseError as exc:
            if exc.status_code == 401:
                ended()
        except APIError:
            message.text = "Backend unavailable. Please try again."

    doc.add_periodic_callback(check_session, 30000)

    def cleanup(session_context):
        state.documents.discard(session_context.id)
        asyncio.get_running_loop().create_task(api.client.aclose())

    doc.on_session_destroyed(cleanup)
    # Wait until the browser can receive a redirect on revoked credentials.
    doc.on_event(DocumentReady, lambda event: request("GET", "users/me", signed_in))
    doc.js_on_event(
        DocumentReady,
        CustomJS(
            code="""
        window.addEventListener("pageshow", event => {
            if (event.persisted) location.reload()
        })
    """
        ),
    )
