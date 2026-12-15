from collections.abc import Callable
from html import escape

from bokeh.layouts import column, row
from bokeh.models import Button, Div

from frontend.components.event_times import display
from frontend.components.ui import comparison

INDICATORS = {
    "total": "All offers",
    "active": "Active offers",
    "saved": "Currently saved",
    "applied": "Applications sent",
    "converted": "Offers after application",
    "awaiting": "Awaiting response",
    "offers_received": "Offers received",
    "accepted": "Accepted",
    "expiring": "Expiring in 3 days",
    "no_response": "No response in 14 days",
    "high_rated": "Highly rated and unsent",
}


def dashboard_page(data: dict, show: Callable, offers: Callable, recruitment: Callable) -> None:
    def card(key: str) -> Button:
        upcoming = key == "upcoming"
        value = len(data[key]) if upcoming else data[key]
        title = "Events in 7 days" if upcoming else INDICATORS[key]
        widget = Button(
            label=f"{value}  |  {title}",
            name="dashboard_" + key,
            height=66,
            min_width=210,
            css_classes=["metric"],
            sizing_mode="stretch_width",
            button_type="primary" if value else "default",
            html_attributes={"data-testid": "dashboard-" + key},
        )
        widget.on_click(
            lambda: recruitment(True) if upcoming else offers("" if key == "total" else key)
        )
        return widget

    def cards(*keys: str):
        return row(*(card(k) for k in keys), sizing_mode="stretch_width")

    percent = data["conversion"]
    metric = f"{percent:g}%" if percent is not None else "No applications"
    conversion = card("converted")
    conversion.label = f"Application to offer  |  {metric}  ({data['converted']} of {data['applied']} applications)"
    conversion.min_width = 280
    conversion.html_attributes = {"data-testid": "dashboard-conversion"}
    recent = "".join(
        f"<p>{display(item['created_at'])} &nbsp; <b>{escape(item['title'])}</b> &middot; {escape(item['status'])}</p>"
        for item in data["recent"]
    )
    meetings = "".join(
        f"<p>{display(e['start'])} &nbsp; {escape(e['title'])}</p>" for e in data["upcoming"][:8]
    )
    show(
        Div(text="<h2>Dashboard</h2>Current offers and applications"),
        cards("total", "active", "saved", "awaiting"),
        Div(
            text="<h3>Recorded stages</h3>Each offer counts once per stage, including direct entry."
        ),
        cards("applied", "offers_received", "accepted"),
        conversion,
        Div(
            text="<h3>Needs attention</h3>Response is based on recorded progress. JobTracker cannot see email."
        ),
        cards("expiring", "no_response", "high_rated", "upcoming"),
        comparison(
            column(
                Div(
                    css_classes=["panel"],
                    sizing_mode="stretch_width",
                    html_attributes={"data-testid": "recent-activity"},
                    text="<h3>Recent status activity</h3>" + (recent or "No recorded changes."),
                ),
                sizing_mode="stretch_width",
            ),
            column(
                Div(
                    css_classes=["panel"],
                    sizing_mode="stretch_width",
                    html_attributes={"data-testid": "upcoming-events"},
                    text="<h3>Upcoming events</h3>"
                    + (meetings or "No events scheduled this week."),
                ),
                sizing_mode="stretch_width",
            ),
        ),
    )
