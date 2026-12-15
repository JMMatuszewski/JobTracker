from collections.abc import Callable
from html import escape
from math import sqrt

from bokeh.layouts import column, row
from bokeh.models import DatePicker, Div, TabPanel, Tabs
from bokeh.transform import dodge

from frontend.api.session import SessionAPI
from frontend.components.charts import (
    BLUE,
    TEAL,
    bars,
    chart,
    choice,
    grid,
    note,
    source,
    table,
    timeline,
)
from frontend.components.editors import GROUPS, OFFER_STATUS, OPTIONS
from frontend.components.salary_charts import salary_panel
from frontend.components.suggestions import search_input
from frontend.components.ui import comparison, identified, toolbar


def market_panel(report: dict):
    total = report["total"]
    counts = report["counts"]
    dimension = choice(
        "market_dimension", "Measure", [(k, k.replace("_", " ").title()) for k in counts]
    )
    top = choice("market_top", "Top values", ["5", "10", "20", "50", "All"], "10", 120)
    output = column(sizing_mode="stretch_width")
    comparison = column(sizing_mode="stretch_width")
    split = choice("demand_dimension", "Compare demand by", ["categories", "seniorities"])
    left = choice("demand_left", "First group", [])
    right = choice("demand_right", "Second group", [])
    controls = toolbar(split, left, right)
    updating = False

    def compare():
        if updating or not controls.visible:
            return
        groups = report["comparisons"][split.value][dimension.value]
        labels = [left.value, right.value]
        if not all(name in groups for name in labels) or left.value == right.value:
            comparison.children = [
                note("Select two different groups to compare demand.", "demand_empty")
            ]
            return
        a, b = [groups[k] for k in labels]
        pool = set(a["counts"]) | set(b["counts"])
        tech = sorted(pool, key=lambda k: (-a["counts"].get(k, 0) - b["counts"].get(k, 0), k))
        if top.value != "All":
            tech = tech[: int(top.value)]
        if not tech:
            comparison.children = [note("No demand recorded for these groups.", "demand_empty")]
            return
        records = [
            {"technology": t, "first": a["counts"].get(t, 0), "second": b["counts"].get(t, 0)}
            for t in tech
        ]
        for rec in records:
            rec.update(
                first_pct=round(100 * rec["first"] / a["total"], 2),
                second_pct=round(100 * rec["second"] / b["total"], 2),
            )
        fields = list(records[0])
        data = source(records, fields, "demand_source")
        p = chart(
            "technology_comparison",
            "Demand within each group",
            [
                ("Technology", "@technology"),
                ("First", "@first (@first_pct%)"),
                ("Second", "@second (@second_pct%)"),
            ],
            height=max(300, 100 + len(tech) * 40),
            y_range=list(reversed(tech)),
            x_range=(0, 105),
            x_axis_label="Share of group (%)",
        )
        for field, color, shift, label in zip(
            ("first_pct", "second_pct"), (TEAL, BLUE), (0.19, -0.19), labels, strict=True
        ):
            p.hbar(
                y=dodge("technology", shift, range=p.y_range),
                right=field,
                source=data,
                height=0.33,
                color=color,
                legend_label=f"{label} (n={groups[label]['total']})",
            )
        p.legend.click_policy = "hide"
        legend = p.legend[0]
        legend.orientation = "horizontal"
        p.center.remove(legend)
        p.add_layout(legend, "above")
        comparison.children = [p, grid(data, fields, "demand_table", 180)]

    def reset_groups():
        nonlocal updating
        updating = True
        names = list(report["comparisons"][split.value][dimension.value])
        left.options = right.options = names
        if left.value not in names:
            left.value = names[0] if names else ""
        if right.value not in names:
            right.value = next((name for name in names if name != left.value), "")
        updating = False
        compare()

    def draw():
        key = dimension.value
        values = list(counts[key].items())
        if top.value != "All":
            values = values[: int(top.value)]
        rows = [{"label": k, "count": n, "percent": round(n * 100 / total, 2)} for k, n in values]
        output.children = [
            bars("market_frequency", key.replace("_", " ").title() + f" · {total} offers", rows)
        ]
        controls.visible = comparison.visible = key in (
            "required_technologies",
            "optional_technologies",
        )
        if controls.visible:
            reset_groups()
        else:
            comparison.children = []

    dimension.on_change("value", lambda attr, old, new: draw())
    top.on_change("value", lambda attr, old, new: draw())
    split.on_change("value", lambda attr, old, new: reset_groups())
    for widget in (left, right):
        widget.on_change("value", lambda attr, old, new: compare())
    draw()
    return column(
        row(dimension, top),
        note(
            "Percentages use all matching offers. Each value counts once per offer. Multi-value totals can exceed 100%.",
            "market_note",
        ),
        output,
        controls,
        comparison,
        sizing_mode="stretch_width",
    )


def outcomes_panel(groups: dict, key: str):
    dimension = choice(key + "_split", "Outcomes by", list(groups))
    area = column(sizing_mode="stretch_width")

    def update():
        rows = groups[dimension.value]
        fields = [
            "group",
            "offers",
            "applied",
            "interview",
            "offer",
            "acceptance",
            "rejection",
            "withdrawal",
            "acceptance_pct",
        ]
        area.children = [
            table(rows, fields, key + "_outcomes")
            if rows
            else note("No groups with recorded values.", key + "_empty")
        ]

    dimension.on_change("value", lambda attr, old, new: update())
    update()
    return column(
        dimension,
        note(
            "Success = recorded acceptance after application / recorded applications in this group. A blank rate means no denominator.",
            key + "_definition",
        ),
        area,
        sizing_mode="stretch_width",
    )


def performance_panel(report: dict):
    data = report["recruitment"]
    stages = [{"label": k, "count": v} for k, v in report["funnel"].items()]
    current = [{"label": k, "count": v} for k, v in report["counts"]["status"].items()]
    durations = [
        {k: round(v, 3) if isinstance(v, float) else v for k, v in item.items()}
        for item in data["durations"]
    ]
    return column(
        note(
            "Stages count unique offers ever observed. Skipped stages are not inferred, so counts can increase. Current status is shown separately.",
            "funnel_note",
        ),
        comparison(
            bars("funnel", "Observed stages", stages),
            bars("current_status", "Current status", current),
        ),
        note(
            "Only stages after the first Applied record count toward conversions. Percentages use all recorded applications in this sample.",
            "conversion_note",
        ),
        table(data["conversions"], ["outcome", "count", "applications", "percent"], "conversions"),
        note(
            "Days from first application to the first later record. Response is a progress proxy. Missing outcomes are excluded.",
            "duration_note",
        ),
        table(
            durations,
            ["milestone", "eligible", "excluded", "mean_days", "median_days"],
            "durations",
        ),
        timeline(
            "application_activity",
            "First applications by month",
            data["activity"],
            "month",
            "count",
            "Applications",
        ),
        outcomes_panel(data["groups"], "performance"),
        sizing_mode="stretch_width",
    )


def ratings_panel(report: dict):
    r = report["ratings"]
    excluded = r["excluded"]

    def distribution(key):
        return bars(
            "rating_" + key,
            key.title() + f" · {excluded[key]} missing",
            [
                {"label": str(item["rating"]), "count": item["count"]}
                for item in r["distribution"][key]
            ],
        )

    records = [
        dict(item, size=0 if not item["count"] else 9 + 35 * sqrt(item["count"] / report["total"]))
        for item in r["pairs"]
    ]
    fields = ["attractiveness", "chance", "count"]
    data = source(records, [*fields, "size"], "rating_pairs")
    plot = chart(
        "rating_scatter",
        f"Rating pairs · {excluded['pair']} excluded",
        [("Attractiveness", "@attractiveness"), ("Chance", "@chance"), ("Offers", "@count")],
        x_range=(0.5, 5.5),
        y_range=(0.5, 5.5),
        height=345,
        x_axis_label="Attractiveness",
        y_axis_label="Estimated chance",
    )
    plot.scatter(x="attractiveness", y="chance", size="size", source=data, color=TEAL, alpha=0.78)
    plot.xaxis.ticker = plot.yaxis.ticker = [1, 2, 3, 4, 5]
    return column(
        note(
            "Estimated chance uses a 1-5 rating scale. Larger circles represent more offers at the same pair of ratings.",
            "ratings_note",
        ),
        comparison(distribution("attractiveness"), distribution("chance")),
        comparison(plot, grid(data, fields, "rating_table", 340)),
        outcomes_panel(r["groups"], "ratings"),
        sizing_mode="stretch_width",
    )


def analytics_page(
    api: SessionAPI, run: Callable, show: Callable, button: Callable, message: Div
) -> None:
    fields = {}
    for key, label in (("start_date", "From"), ("end_date", "Through")):
        fields[key] = DatePicker(title=label, width=165, **identified("analytics_" + key))
    for key, options in {
        "date_basis": ["publication", "creation", "application"],
        "status": ["", *OFFER_STATUS],
        "availability": ["", *OPTIONS["availability"]],
        "arrangement": ["", *GROUPS["work_arrangements"]],
        "contract": ["", "B2B", "UoP", "UZ", "UoD", "Other"],
        "technology_role": ["either", "required", "optional"],
        "attractiveness": OPTIONS["attractiveness"],
        "chance": OPTIONS["chance"],
    }.items():
        fields[key] = choice("analytics_" + key, key.replace("_", " ").title(), options, width=168)
    for key in ("company", "category", "seniority", "location", "technology"):
        widget = search_input("analytics_" + key, key.title(), [])
        widget.width = 168
        fields[key] = widget
    defaults = {k: w.value for k, w in fields.items()}
    summary = Div(**identified("analytics_sample"), sizing_mode="stretch_width")
    empty = note("No matching offers. Change the filters or clear them.", "analytics_empty")
    empty.visible = False
    panels = [
        TabPanel(title=title, child=column(sizing_mode="stretch_width"))
        for title in ("Market", "Salary", "Recruitment", "Ratings")
    ]
    tabs = Tabs(tabs=panels, sizing_mode="stretch_width", **identified("analytics_tabs"))
    tabs.visible = False
    builders = [market_panel, salary_panel, performance_panel, ratings_panel]
    report = {}
    preferences = {}
    remembered = (
        "market_dimension",
        "market_top",
        "salary_group",
        "salary_dimension",
        "performance_split",
        "ratings_split",
    )

    def open_tab():
        panel = panels[tabs.active].child
        if report.get("total") and not panel.children:
            section = builders[tabs.active](report)
            for key, selected in preferences.items():
                widget = section.select_one({"name": key})
                if widget and selected in [
                    option[0] if isinstance(option, tuple) else option for option in widget.options
                ]:
                    widget.value = selected
            panel.children = [section]

    tabs.on_change("active", lambda attr, old, new: open_tab())

    def load():
        params = {k: str(w.value).strip() for k, w in fields.items() if w.value}
        if params.get("start_date", "") > params.get("end_date", "9999-12-31"):
            message.text = "Start date must be on or before end date."
            return

        def ready(data):
            nonlocal report
            report = data
            for key in remembered:
                widget = tabs.select_one({"name": key})
                if widget:
                    preferences[key] = widget.value
            for panel in panels:
                panel.child.children = []
            text = " · ".join(f"{k.replace('_', ' ')} = {v}" for k, v in params.items())
            summary.text = f"<b>{data['total']} matching offers</b> &nbsp; {escape(text)}"
            tabs.visible = bool(report["total"])
            empty.visible = not tabs.visible
            open_tab()

        run(
            lambda: api.request("GET", "analytics", params=dict(params, include_offers=False)),
            ready,
        )

    def clear():
        for key, w in fields.items():
            w.value = defaults[key]
        load()

    def options(data):
        for key in ("company", "category", "seniority", "location", "technology"):
            fields[key].completions = data[key]
        load()

    show(
        Div(
            text="<h2>Analytics</h2>Dates are inclusive UTC calendar dates. Missing dates are excluded only when a bound is set."
        ),
        toolbar(
            *(fields[k] for k in ("date_basis", "start_date", "end_date", "company", "location"))
        ),
        toolbar(
            *(fields[k] for k in ("category", "seniority", "contract", "arrangement", "status"))
        ),
        toolbar(
            *(
                fields[k]
                for k in (
                    "availability",
                    "technology",
                    "technology_role",
                    "attractiveness",
                    "chance",
                )
            )
        ),
        row(button("Apply filters", load, "primary"), button("Clear filters", clear)),
        summary,
        empty,
        tabs,
    )
    run(lambda: api.request("GET", "job-offers/suggestions"), options)
