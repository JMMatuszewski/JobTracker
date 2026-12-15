import asyncio
from html import escape

from bokeh.document import without_document_lock
from bokeh.io import curdoc
from bokeh.layouts import column, row
from bokeh.models import (
    Button,
    ColumnDataSource,
    DataTable,
    Div,
    PasswordInput,
    TableColumn,
    TextInput,
    Toggle,
)

from frontend.api.exceptions import APIError
from frontend.api.session import SessionAPI
from frontend.pages.analytics import analytics_page
from frontend.pages.dashboard import dashboard_page
from frontend.pages.offers import offers_page
from frontend.pages.recruitment import recruitment_page


def initialize() -> None:
    doc = curdoc()
    doc.title = "JobTracker"
    api = SessionAPI()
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
                failure_type = type(exc)
                error = (
                    str(exc)
                    if isinstance(exc, APIError)
                    else "Unexpected application error. Please try again."
                )

                def finish_error():
                    nonlocal busy
                    busy = False
                    message.text = escape(error)
                    if failure:
                        failure(failure_type)

                doc.add_next_tick_callback(finish_error)
            else:

                def finish():
                    nonlocal busy
                    busy = False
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

    def login_page():
        navigation.children = []
        username = TextInput(title="Username or email", name="login_username")
        password = PasswordInput(title="Password", name="login_password")
        remember = Toggle(label="Remember me")

        def login():
            payload = {
                "username": username.value.strip(),
                "password": password.value,
                "remember_me": remember.active,
            }
            password.value = ""
            request("POST", "auth/login", signed_in, json=payload)

        show(
            Div(text="<h2>Sign in</h2>"),
            username,
            password,
            remember,
            button("Login", login, "primary"),
            button("Register", registration),
        )

    def registration():
        username = TextInput(title="Username")
        email = TextInput(title="Email")
        password = PasswordInput(title="Password (at least 12 characters)")
        confirmation = PasswordInput(title="Confirm password")

        def submit():
            payload = {
                "username": username.value.strip(),
                "email": email.value.strip(),
                "password": password.value,
                "confirmation": confirmation.value,
            }
            password.value = confirmation.value = ""
            request("POST", "auth/register", lambda _: login_page(), json=payload)

        show(
            Div(text="<h2>Registration</h2>"),
            username,
            email,
            password,
            confirmation,
            button("Create account", submit, "primary"),
            button("Back to login", login_page),
        )

    def signed_in(data):
        user.update(data)
        navigation.children = [
            button("Dashboard", dashboard),
            button("Job offers", lambda: offers()),
            button("Recruitment", lambda: recruitment()),
            button("Analytics", analytics),
            button("Profile", profile),
            Div(text='<a href="/playground" target="_blank">Automation Playground</a>'),
        ]
        if user.get("is_admin"):
            navigation.children.append(button("Administration", administration))
        navigation.children.append(
            button("Logout", lambda: request("POST", "auth/logout", logged_out))
        )
        dashboard()

    def logged_out(_):
        user.clear()
        api.client.cookies.clear()
        login_page()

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
            current = PasswordInput(title="Current password")
            password = PasswordInput(title="New password")
            confirmation = PasswordInput(title="Confirm password")

            def change():
                payload = {
                    "current_password": current.value,
                    "password": password.value,
                    "confirmation": confirmation.value,
                }
                current.value = password.value = confirmation.value = ""
                request("POST", "users/me/password", logged_out, json=payload)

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
                current,
                password,
                confirmation,
                button("Change password", change),
                button("Manage sessions", sessions),
            )

        request("GET", "users/me", render)

    def sessions():
        def render(records):
            source, grid = table(
                records,
                ["id", "created_at", "expires_at", "revoked_at", "user_agent", "ip_address"],
            )

            def revoke():
                if source.selected.indices:
                    sid = records[source.selected.indices[0]]["id"]
                    request("DELETE", f"users/me/sessions/{sid}", lambda _: sessions())

            show(
                button("Back to profile", profile), grid, button("Revoke session", revoke, "danger")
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

    def cleanup(_context):
        asyncio.get_running_loop().create_task(api.client.aclose())

    doc.on_session_destroyed(cleanup)
    login_page()
