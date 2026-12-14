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
    Select,
    TableColumn,
    TextInput,
    Toggle,
)
from bokeh.plotting import figure

from frontend.api.exceptions import APIError
from frontend.api.session import SessionAPI
from frontend.components.editors import build_editor

STATUSES = [
    "Saved",
    "Applied",
    "HR Interview",
    "Technical Interview",
    "Recruitment Task",
    "Awaiting Decision",
    "Offer Received",
    "Accepted",
    "Rejected",
    "Withdrawn",
    "Not Interested",
]
OFFER_FIELDS = {
    "title": "",
    "company": "",
    "url": "",
    "client_company": None,
    "company_type": "unknown",
    "location": "",
    "address": "",
    "description": "",
    "source": "",
    "publication_date": None,
    "expiration_date": None,
    "english": None,
    "experience_years": None,
    "recruitment_mode": "unknown",
    "attractiveness": None,
    "chance": None,
    "notes": "",
    "availability": "Unknown",
    "status": "Saved",
    "categories": [],
    "seniorities": [],
    "work_arrangements": [],
    "employment_types": [],
    "required_technologies": [],
    "optional_technologies": [],
    "contracts": [],
}
EVENT_FIELDS = {
    "offer_id": 0,
    "title": "",
    "kind": "other",
    "status": "scheduled",
    "start": "",
    "end": "",
    "mode": "unknown",
    "meeting_url": None,
    "address": "",
    "contact_person": "",
    "email": None,
    "phone": "",
    "preparation": "",
    "feedback": "",
}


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

    def run(action, success):
        nonlocal busy
        if busy:
            message.text = "Please wait for the current request."
            return
        busy = True
        message.text = "Working…"

        @without_document_lock
        async def execute():
            try:
                result = await action()
            except Exception as exc:
                error = (
                    str(exc)
                    if isinstance(exc, APIError)
                    else "Unexpected application error. Please try again."
                )

                def finish_error():
                    nonlocal busy
                    busy = False
                    message.text = escape(error)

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
        widget = Button(label=label, button_type=kind, name=label.lower().replace(" ", "_"))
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
            button("Job offers", offers),
            button("Recruitment", recruitment),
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
        def render(data):
            cards = row(
                *[
                    Div(
                        text=f"<h3>{escape(key.title())}</h3><h2>{data.get(key, 0)}</h2>",
                        width=180,
                        styles={
                            "background-color": "#edf3f8",
                            "padding": "12px",
                            "border-radius": "8px",
                            "color": "#17334b",
                        },
                    )
                    for key in ("total", "active", "applied", "upcoming")
                ]
            )
            attention = Div(
                text="<h3>Needs attention</h3>"
                + "".join(
                    f"<p>{escape(key.replace(chr(95), chr(32)).title())}: {len(ids)}</p>"
                    for key, ids in data.get("attention", {}).items()
                )
            )
            show(Div(text="<h2>Dashboard</h2>"), cards, attention)

        request("GET", "analytics", render)

    def editor(defaults, record, submit):
        return build_editor(defaults, record, submit, message, button)

    def offers():
        search = TextInput(title="Search title or company")
        status_filter = Select(title="Application status", value="", options=["", *STATUSES])
        availability_filter = Select(
            title="Availability",
            value="",
            options=["", "Active", "Expired", "Withdrawn", "Unknown"],
        )
        deleted = Toggle(label="Show deleted")
        page = 0
        results = column(sizing_mode="stretch_width")

        def load():
            request(
                "GET",
                "job-offers",
                render,
                params={
                    "q": search.value,
                    "deleted": deleted.active,
                    "offset": page * 50,
                    "limit": 50,
                    "status": status_filter.value,
                    "availability": availability_filter.value,
                },
            )

        def move(delta):
            nonlocal page
            page = max(0, page + delta)
            load()

        def edit(record=None):
            record = record or {}
            oid = record.get("id")

            def submit(payload):
                request(
                    "PUT" if oid else "POST",
                    f"job-offers/{oid}" if oid else "job-offers",
                    lambda _: offers(),
                    json=payload,
                )

            show(
                Div(text="<h2>Offer editor</h2>"),
                button("Back", offers),
                editor(OFFER_FIELDS, record, submit),
            )

        def render(records):
            source, grid = table(
                records,
                [
                    "id",
                    "title",
                    "company",
                    "location",
                    "status",
                    "availability",
                    "attractiveness",
                    "chance",
                ],
            )

            def selected(callback):
                if not source.selected.indices:
                    message.text = "Select an offer first"
                    return
                callback(records[source.selected.indices[0]])

            def history(record):
                request(
                    "GET",
                    f"job-offers/{record['id']}/history",
                    lambda data: show(
                        button("Back", offers), table(data, ["status", "notes", "created_at"])[1]
                    ),
                )

            def remove(record):
                oid = record["id"]
                show(
                    Div(text="Confirm deletion of " + escape(record["title"])),
                    button(
                        "Confirm delete",
                        lambda: request(
                            "DELETE",
                            f"job-offers/{oid}",
                            lambda _: offers(),
                            params={"permanent": deleted.active},
                        ),
                        "danger",
                    ),
                    button("Cancel", offers),
                )

            def duplicate(record):
                copy = dict(record)
                copy.pop("id", None)
                copy["url"] = ""
                edit(copy)

            results.children = [
                grid,
                row(
                    button("Edit", lambda: selected(edit)),
                    button("Duplicate", lambda: selected(duplicate)),
                    button("History", lambda: selected(history)),
                    button("Delete", lambda: selected(remove), "danger"),
                    button(
                        "Restore",
                        lambda: selected(
                            lambda r: request(
                                "POST", f"job-offers/{r['id']}/restore", lambda _: offers()
                            )
                        ),
                    ),
                ),
                row(
                    button("Previous", lambda: move(-1)),
                    Div(text=f"Page {page + 1}"),
                    button("Next", lambda: move(1)),
                ),
            ]

        show(
            Div(text="<h2>Job offers</h2>"),
            row(search, status_filter, availability_filter),
            row(
                deleted,
                button("Search", lambda: move(-page)),
                button("Add offer", lambda: edit(), "primary"),
            ),
            results,
        )
        load()

    def recruitment():
        def edit(record=None):
            record = record or {}
            eid = record.get("id")

            def submit(payload):
                request(
                    "PUT" if eid else "POST",
                    f"recruitment/{eid}" if eid else "recruitment",
                    lambda _: recruitment(),
                    json=payload,
                )

            show(
                Div(
                    text="<h2>Recruitment event</h2><p>Enter start/end as ISO datetime with offset, e.g. 2026-12-15T10:00:00+01:00.</p>"
                ),
                button("Back", recruitment),
                editor(EVENT_FIELDS, record, submit),
            )

        def render(records):
            source, grid = table(
                records, ["id", "offer_id", "title", "kind", "status", "start", "end"]
            )

            def selected(callback):
                if source.selected.indices:
                    callback(records[source.selected.indices[0]])
                else:
                    message.text = "Select an event first"

            def remove(record):
                show(
                    Div(text="Confirm event deletion"),
                    button(
                        "Confirm delete",
                        lambda: request(
                            "DELETE", f"recruitment/{record['id']}", lambda _: recruitment()
                        ),
                        "danger",
                    ),
                    button("Cancel", recruitment),
                )

            show(
                Div(text="<h2>Recruitment events</h2>"),
                row(
                    button("Add event", lambda: edit(), "primary"),
                    button("Edit event", lambda: selected(edit)),
                    button("Delete event", lambda: selected(remove)),
                ),
                grid,
            )

        request("GET", "recruitment", render)

    def analytics():
        filters = {
            key: TextInput(title=key.title())
            for key in ("category", "technology", "status", "location")
        }
        charts = column(sizing_mode="stretch_width")

        def render(data):
            plots = []
            for key, counts in {**data.get("counts", {}), "funnel": data.get("funnel", {})}.items():
                if not counts:
                    continue
                labels = list(counts)
                source = ColumnDataSource({"label": labels, "count": list(counts.values())})
                plot = figure(
                    x_range=labels,
                    height=280,
                    title=key.replace("_", " ").title(),
                    tools="pan,wheel_zoom,box_zoom,reset,save,hover",
                    tooltips=[("Category", "@label"), ("Count", "@count")],
                    sizing_mode="stretch_width",
                )
                plot.vbar(x="label", top="count", width=0.8, source=source)
                plot.xaxis.major_label_orientation = 0.8
                plots.append(plot)
            salaries = data.get("salary_summary", [])
            if salaries:
                plots.extend(
                    [
                        Div(
                            text="<h3>Salary range midpoint statistics</h3><p>Grouped by contract, currency, basis and period. Only complete ranges included.</p>"
                        ),
                        table(
                            salaries,
                            ["kind", "currency", "basis", "period", "count", "median", "q1", "q3"],
                        )[1],
                    ]
                )
            charts.children = plots or [Div(text="No matching data")]

        def load():
            request(
                "GET",
                "analytics",
                render,
                params={key: widget.value for key, widget in filters.items()},
            )

        show(
            Div(text="<h2>Analytics</h2>"),
            row(*filters.values()),
            button("Apply filters", load),
            charts,
        )
        load()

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
