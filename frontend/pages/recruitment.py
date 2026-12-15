import json
from collections.abc import Callable
from datetime import UTC, datetime, timedelta
from html import escape
from uuid import uuid4

from bokeh.layouts import column, row
from bokeh.models import Div

from frontend.api.exceptions import ScheduleOverlap
from frontend.api.session import SessionAPI
from frontend.components.attachments import attachment_panel
from frontend.components.editors import build_editor
from frontend.components.event_times import ZONE, display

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


def calendar_frame(events: list[dict], state: dict, action: Callable):
    channel = Div(
        name="calendar_channel_" + uuid4().hex,
        visible=False,
        tags=[
            json.dumps(
                {
                    **state,
                    "zone": ZONE.key,
                    "events": [
                        {
                            "id": str(e["id"]),
                            "title": f"{e['title']} - {e['offer']}",
                            "start": e["start"],
                            "end": e["end"],
                            "status": e["status"],
                        }
                        for e in events
                    ],
                }
            )
        ],
    )

    def changed(attr, old, new):
        if len(new) != 2 or not isinstance(new[1], str):
            return
        try:
            event = json.loads(new[1])
            if not isinstance(event, dict):
                return
            if event["type"] == "navigate":
                if event["view"] in ("dayGridMonth", "timeGridWeek", "timeGridDay"):
                    state.update(
                        view=event["view"], date=datetime.fromisoformat(event["date"]).isoformat()
                    )
            else:
                action(event)
        except ValueError, TypeError, KeyError, OverflowError:
            return

    channel.on_change("tags", changed)
    frame = Div(
        stylesheets=[":host > div {width:100%;}"],
        text=f'<iframe title="Recruitment calendar" data-testid="calendar-frame" src="/calendar/index.html#{channel.name}" style="border:0;width:100%;height:720px"></iframe>',
        height=725,
        sizing_mode="stretch_width",
    )
    return column(channel, frame, sizing_mode="stretch_width")


def recruitment_page(
    api: SessionAPI,
    run: Callable,
    show: Callable,
    table: Callable,
    button: Callable,
    message: Div,
    *,
    upcoming: bool = False,
) -> None:
    state = {"view": "dayGridMonth", "date": datetime.now(UTC).isoformat()}
    mode = "Table" if upcoming else "Calendar"
    offers = {}
    events = {}
    warning = column(name="schedule_warning", sizing_mode="stretch_width")
    heading = Div(text="<h2>Recruitment</h2>All times in Europe/Warsaw")

    if upcoming:
        heading.text += " | Scheduled in the next 7 days"

    async def load():
        jobs = await api.request("GET", "recruitment/offers")
        return jobs, await api.request("GET", "recruitment", params={"upcoming": upcoming})

    def refresh(notice=""):
        def ready(data):
            jobs, records = data
            offers.clear()
            offers.update({o["id"]: f"{o['title']} - {o['company']} (#{o['id']})" for o in jobs})
            events.clear()
            for item in records:
                item["offer"] = offers.get(item["offer_id"], "Unavailable offer")
                events[str(item["id"])] = item
            render(mode)
            if notice:
                message.text = notice

        run(load, ready)

    def cancel():
        warning.children = []
        message.text = "Cancelled. No changes were saved."

    def save(method, path, payload, confirmed=False):
        warning.children = []

        def failed(kind):
            if kind is ScheduleOverlap:
                warning.children = [
                    Div(
                        text="<b>Overlapping event</b> - Save this time anyway?",
                        html_attributes={"data-testid": "overlap-warning"},
                    ),
                    row(
                        button(
                            "Confirm overlap", lambda: save(method, path, payload, True), "warning"
                        ),
                        button("Cancel overlap", cancel),
                    ),
                ]

        def saved(record):
            state["date"] = record["start"]
            refresh("Event rescheduled." if method == "PATCH" else "Event saved.")

        run(
            lambda: api.request(method, path, json=payload, params={"confirm_overlap": confirmed}),
            saved,
            failed,
        )

    def edit(record=None):
        warning.children = []
        if not offers:
            message.text = "Create a job offer first."
            return
        start = datetime.now(UTC).replace(minute=0, second=0, microsecond=0) + timedelta(hours=1)
        record = record or {
            "start": start.isoformat(),
            "end": (start + timedelta(hours=1)).isoformat(),
        }
        eid = record.get("id")
        path = f"recruitment/{eid}"

        def submit(payload):
            save("PUT" if eid else "POST", path if eid else "recruitment", payload)

        def history(items):
            lines = []
            for item in reversed(items):
                data = item["snapshot"]
                previous = data.get("previous")
                old = (
                    f"Previously {display(previous['start'])} to {display(previous['end'])}<br>"
                    if previous
                    else ""
                )
                lines.append(
                    f"<p><b>{display(item['created_at'])}</b> {escape(data['title'])} ({escape(data['status'])})<br>{old}{display(data['start'])} to {display(data['end'])}</p>"
                )
            show(
                heading,
                button("Back to editor", editor),
                Div(name="event_history", text="".join(lines) or "No recorded changes."),
            )

        def files():
            show(
                heading,
                button("Back to editor", editor),
                attachment_panel(eid, api, run, button, message),
            )

        controls = [button("Back to events", lambda: render(mode))]
        if eid:
            controls.extend(
                [
                    button(
                        "History",
                        lambda: run(lambda: api.request("GET", path + "/history"), history),
                    ),
                    button("Attachments", files),
                    button("Delete event", lambda: remove(record), "danger"),
                ]
            )
        form = build_editor(
            EVENT_FIELDS,
            record,
            submit,
            message,
            button,
            offers=[(str(k), v) for k, v in offers.items()],
        )

        def editor():
            show(heading, row(*controls), warning, form)

        editor()

    def remove(record):
        def confirm():
            run(
                lambda: api.request("DELETE", f"recruitment/{record['id']}"),
                lambda _: refresh("Event deleted."),
            )

        show(
            heading,
            Div(
                text="Delete this event and its attachments? " + escape(record["title"]),
                name="delete_confirmation",
            ),
            row(
                button("Confirm delete", confirm, "danger"), button("Cancel", lambda: render(mode))
            ),
        )

    def action(event):
        if warning.children:
            message.text = "Confirm or cancel the current warning first."
            return
        kind = event["type"]
        if kind == "edit":
            edit(events[event["id"]])
        elif kind in ("create", "times"):
            times = {
                key: datetime.fromisoformat(event[key]).isoformat() for key in ("start", "end")
            }
            if kind == "create":
                edit(times)
            else:
                eid = events[event["id"]]["id"]
                save("PATCH", f"recruitment/{eid}/times", times)

    def render(view):
        nonlocal mode
        mode = view
        warning.children = []
        controls = row(
            button("Calendar", lambda: render("Calendar")),
            button("Table", lambda: render("Table")),
            button("Add event", edit, "primary"),
            button("Refresh", refresh),
        )
        if upcoming:
            controls.children.append(
                button(
                    "Show all events",
                    lambda: recruitment_page(api, run, show, table, button, message),
                )
            )
        records = list(events.values())
        if mode == "Calendar":
            panel = calendar_frame(records, state, action)
        else:
            rows = [dict(e, start=display(e["start"]), end=display(e["end"])) for e in records]
            source, grid = table(rows, ["id", "offer", "title", "kind", "status", "start", "end"])
            grid.name = "recruitment_table"

            def selected(callback):
                if source.selected.indices:
                    callback(records[source.selected.indices[0]])
                else:
                    message.text = "Select an event first."

            panel = column(
                row(
                    button("Edit event", lambda: selected(edit)),
                    button("Delete event", lambda: selected(remove), "danger"),
                ),
                grid,
                sizing_mode="stretch_width",
            )
        show(heading, controls, warning, panel)

    refresh()
