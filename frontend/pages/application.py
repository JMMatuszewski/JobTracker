import asyncio
from html import escape

from bokeh.document import without_document_lock
from bokeh.events import DocumentReady
from bokeh.io import curdoc
from bokeh.layouts import column, row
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
    message = Div(name="notification")
    body = column(sizing_mode="stretch_width")
    navigation = row(sizing_mode="stretch_width")
    root = column(
        Div(
            text='<div style="background:#17334b;color:white;padding:22px;border-radius:10px"><h1 style="margin:0">JobTracker</h1><p>Job Application Manager</p></div>',
            sizing_mode="stretch_width",
        ),
        navigation,
        message,
        body,
        sizing_mode="stretch_width",
    )
    doc.add_root(root)
    user = {}
    busy = False

    def run(action, success, failure=None):
        nonlocal busy
        if busy:
            message.text = "Please wait for the current request."
            if failure:
                failure(RuntimeError)
            return
        busy = True
        message.text = "Working…"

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
                    nonlocal busy
                    busy = False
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
                    nonlocal busy
                    busy = False
                    if not state.valid:
                        ended()
                        return
                    message.text = "Done"
                    success(result)

                doc.add_next_tick_callback(finish)

        doc.add_next_tick_callback(execute)

    def button(label, callback, kind="default"):
        widget = Button(
            label=label,
            button_type=kind,
            name=label.lower().replace(" ", "_"),
            html_attributes={"data-testid": label.lower().replace(" ", "-")},
        )
        widget.on_click(callback)
        return widget

    def request(method, path, success, **kwargs):
        run(lambda: api.request(method, path, **kwargs), success)

    def show(*widgets):
        body.children = list(widgets)

    def ended():
        user.clear()
        navigation.children = []
        show()
        message.text = '<a data-testid="session-expired" href="/account/login">Session ended. Sign in again.</a>'
        message.tags = ["ended"]

    message.js_on_change(
        "tags", CustomJS(code="if(cb_obj.tags[0]==='ended') location.replace('/account/expired')")
    )

    def signed_in(data):
        user.update(data)
        navigation.children = [
            button("Dashboard", dashboard),
            button("Job offers", lambda: offers()),
            button("Recruitment", lambda: recruitment()),
            button("Analytics", analytics),
            button("Profile", profile),
        ]
        if get_settings().playground_enabled:
            navigation.children.append(
                Div(text='<a href="/playground" target="_blank">Automation Playground</a>')
            )
        if user.get("is_admin"):
            navigation.children.append(button("Administration", administration))
        navigation.children.append(
            Div(text='<a data-testid="logout" href="/account/logout">Logout</a>')
        )
        dashboard()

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
        widget = DataTable(
            source=source,
            columns=[TableColumn(field=key, title=key.replace("_", " ").title()) for key in fields],
            height=300,
            sizing_mode="stretch_width",
            selectable=True,
            index_position=None,
        )
        return source, widget

    def dashboard():
        request(
            "GET",
            "analytics/dashboard",
            lambda data: dashboard_page(data, show, offers, recruitment),
        )

    def offers(focus=""):
        offers_page(api, run, show, table, button, message, focus=focus)

    def recruitment(upcoming=False):
        recruitment_page(api, run, show, table, button, message, upcoming=upcoming)

    def analytics():
        analytics_page(api, run, show, button, message)

    def profile():
        def render(data):
            username = TextInput(title="Username", value=data["username"])
            email = TextInput(title="Email", value=data["email"])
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
            current = next((i + 1 for i, item in enumerate(records) if item["current"]), None)
            confirmation = row()

            def confirm(sid: str):
                confirmation.children = [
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

            show(
                button("Back to profile", profile),
                Div(
                    text=f'<strong data-testid="current-session">Current session is row {current}</strong>'
                ),
                grid,
                button("Revoke session", revoke, "danger"),
                button("Revoke all other sessions", lambda: confirm("others"), "danger"),
                confirmation,
            )

        request("GET", "users/me/sessions", render)

    def administration():
        def render(records):
            source, grid = table(records, ["id", "username", "email", "is_active", "is_admin"])
            technology = TextInput(title="Technology name")

            def activate(active):
                if source.selected.indices:
                    uid = records[source.selected.indices[0]]["id"]
                    request(
                        "PATCH",
                        f"admin/users/{uid}",
                        lambda _: administration(),
                        params={"active": active},
                    )

            show(
                Div(text="<h2>Administration</h2>"),
                grid,
                row(
                    button("Activate", lambda: activate(True)),
                    button("Deactivate", lambda: activate(False)),
                ),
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
