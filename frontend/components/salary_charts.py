from bokeh.layouts import column
from bokeh.models import BooleanFilter, CDSView, Div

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
from frontend.components.ui import comparison, identified


def distribution(group: dict, unit: str):
    histogram = source(group["histogram"], ["left", "right", "count"], "salary_bins")
    hist = chart(
        "salary_histogram",
        f"Midpoints · n = {group['count']}",
        [("From", "@left{0,0.00}"), ("To", "@right{0,0.00}"), ("Count", "@count")],
        height=300,
        x_axis_label=unit,
        y_axis_label="Complete ranges",
    )
    hist.quad(
        left="left",
        right="right",
        top="count",
        bottom=0,
        source=histogram,
        color=BLUE,
        line_color="white",
    )
    hist.y_range.start = 0
    fields = ["minimum", "q1", "median", "q3", "maximum", "count"]
    summary = source([group], fields, "salary_box_source")
    box = chart(
        "salary_box",
        "Midpoint quartiles · min-max whiskers",
        [(k.title(), "@" + k) for k in fields],
        height=300,
        y_range=(0, 1),
        x_axis_label=unit,
    )
    box.yaxis.visible = False
    box.ygrid.visible = False
    box.segment(
        x0="minimum", x1="maximum", y0=0.5, y1=0.5, source=summary, line_width=2, color=TEAL
    )
    box.hbar(y=0.5, height=0.38, left="q1", right="q3", source=summary, color=TEAL)
    for field in ("minimum", "median", "maximum"):
        box.segment(
            x0=field, x1=field, y0=0.28, y1=0.72, source=summary, color="#17334b", line_width=3
        )
    box.scatter(x="median", y=0.5, size=10, color="#17334b", source=summary)
    hist.xaxis.major_label_orientation = 0.55
    box.xaxis.major_label_orientation = 0.55
    return comparison(hist, box)


def experience(group: dict, unit: str):
    points = group["points"]
    fields = ["id", "title", "company", "experience", "midpoint", "month"]
    data = source(points, fields, "salary_observations")
    n = group["count"] - group["missing_experience"]
    selected = Div(
        **identified("salary_selection"),
        text="Tap or box-select points to highlight the same offers below.",
    )

    def selection(attr, old, new):
        ids = [str(data.data["id"][i]) for i in new if 0 <= i < len(points)]
        selected.text = (
            f"{len(ids)} selected · Offer IDs " + ", ".join(ids) if ids else "No offers selected."
        )

    data.selected.on_change("indices", selection)
    views = []
    if n:
        p = chart(
            "salary_experience",
            f"Salary vs experience · n = {n}",
            [
                ("Offer ID", "@id"),
                ("Title", "@title"),
                ("Company", "@company"),
                ("Years", "@experience"),
                ("Midpoint", "@midpoint{0,0.00}"),
            ],
            height=330,
            x_axis_label="Experience required (years)",
            y_axis_label=unit,
        )
        p.scatter(
            x="experience",
            y="midpoint",
            source=data,
            size=13,
            color=BLUE,
            alpha=0.72,
            view=CDSView(
                filter=BooleanFilter(booleans=[p["experience"] is not None for p in points])
            ),
        )
        views.extend([p, selected])
    views.append(grid(data, fields, "salary_offers"))
    return column(*views, sizing_mode="stretch_width")


def salary_panel(report: dict):
    groups = report["salary_summary"]
    if not groups:
        return note(
            f"No contracts. {report['total']} matching offers have no salary information.",
            "salary_empty",
        )
    units = [" · ".join(g[k] for k in ("kind", "currency", "basis", "period")) for g in groups]
    first = next((i for i, g in enumerate(groups) if g["count"]), 0)
    selector = choice("salary_group", "Comparable salary group", units, units[first], width=360)
    split = choice("salary_dimension", "Compare by", ["seniorities", "categories"])
    body = column(sizing_mode="stretch_width")
    comparison = column(sizing_mode="stretch_width")

    def compare():
        unit = selector.value
        group = groups[units.index(unit)]
        rows = [
            {
                "label": r["group"],
                "count": r["count"],
                "median": round(r["median"], 3),
                "mean": round(r["mean"], 3),
            }
            for r in group["comparisons"][split.value]
        ]
        comparison.children = [
            bars("salary_comparison", "Median midpoint by " + split.value, rows, "median", unit)
        ]

    def render():
        unit = selector.value
        group = groups[units.index(unit)]
        count = group["count"]
        coverage = table(
            [group],
            ["matching", "comparable", "count", "minimum_only", "maximum_only", "missing"],
            "salary_coverage",
        )
        views = [
            note(
                "Comparable means at least one bound in this unit. Count is complete ranges only. Missing includes other units and absent bounds.",
                "salary_coverage_note",
            ),
            coverage,
        ]
        if count:
            stats = {
                k: round(group[k], 4)
                for k in (
                    "count",
                    "mean",
                    "median",
                    "minimum",
                    "maximum",
                    "std",
                    "q1",
                    "q3",
                    "iqr",
                    "p10",
                    "p90",
                )
            }
            views.extend(
                [
                    note(
                        f"{unit} · n = {count} complete ranges. Population standard deviation and linear percentiles.",
                        "salary_sample",
                    ),
                    table([stats], list(stats), "salary_statistics"),
                    distribution(group, unit),
                    note(
                        f"{group['missing_experience']} missing experience, {group['missing_date']} missing {report['date_basis']} dates. Each exclusion applies only to its chart.",
                        "salary_exclusions",
                    ),
                    experience(group, unit),
                    split,
                    comparison,
                    timeline(
                        "salary_trend",
                        "Monthly median by " + report["date_basis"] + " date",
                        group["comparisons"]["month"],
                        "group",
                        "median",
                        unit,
                    ),
                ]
            )
            compare()
        else:
            views.append(
                note(
                    "No complete ranges in this group. No midpoint statistics calculated.",
                    "salary_empty",
                )
            )
        body.children = views

    selector.on_change("value", lambda attr, old, new: render())
    split.on_change("value", lambda attr, old, new: compare())
    render()
    overview = table(
        groups,
        ["kind", "currency", "basis", "period", "count", "median", "q1", "q3"],
        "salary_groups",
    )
    return column(overview, selector, body, sizing_mode="stretch_width")
