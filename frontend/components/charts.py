"""Chart and table builders. Each view shares sources only for identical observations."""

from html import escape
from typing import Any

from bokeh.layouts import column
from bokeh.models import ColumnDataSource, DataTable, Div, Select, TableColumn
from bokeh.plotting import figure

from frontend.components.ui import FONT, identified

BLUE = "#2069a7"
TEAL = "#09857d"
TOOLS = "pan,wheel_zoom,box_zoom,tap,box_select,reset,save,hover"


def choice(
    key: str, title: str, options: list, value: str | None = None, width: int = 200
) -> Select:
    first = options[0] if options else ""
    if isinstance(first, tuple):
        first = first[0]
    return Select(
        **identified(key),
        title=title,
        options=options,
        value=first if value is None else value,
        width=width,
    )


def note(text: str, name: str) -> Div:
    return Div(**identified(name), text=escape(text), sizing_mode="stretch_width")


def source(rows: list[dict], fields: list[str], name: str) -> ColumnDataSource:
    return ColumnDataSource(name=name, data={k: [r.get(k) for r in rows] for k in fields})


def grid(data: ColumnDataSource, fields: list[str], key: str, height: int = 230) -> DataTable:
    return DataTable(
        **identified(key),
        source=data,
        autosize_mode="none" if len(fields) > 6 else "fit_columns",
        index_position=None,
        height=height,
        sizing_mode="stretch_width",
        columns=[
            TableColumn(field=k, width=154, title=k.replace("_", " ").title().replace("Pct", "%"))
            for k in fields
        ],
    )


def table(rows: list[dict], fields: list[str], key: str):
    data = source(rows, fields, key + "_source")
    return grid(data, fields, key, min(290, 62 + len(rows) * 26))


def chart(key: str, title: str, tips: list[tuple], **options: Any):
    plot = figure(
        **identified(key),
        title=title,
        tools=TOOLS,
        tooltips=tips,
        sizing_mode="stretch_width",
        **options,
    )
    plot.toolbar.autohide = False
    plot.title.text_color = "#17334b"
    plot.title.text_font = FONT
    plot.title.text_font_size = "15px"
    plot.axis.axis_label_text_font_style = "normal"
    plot.axis.major_label_text_color = "#324d65"
    plot.axis.axis_label_text_color = "#18354c"
    plot.grid.grid_line_color = "#e5edf3"
    plot.min_border = 14
    plot.styles = {"border": "1px solid #d5e0ea", "border-radius": "8px"}
    plot.outline_line_color = None
    return plot


def bars(key: str, title: str, rows: list[dict], measure: str = "count", axis: str = "Offers"):
    if not rows:
        return note("No observations for this selection.", key + "_empty")
    fields = list(rows[0])
    data = source(rows, fields, key + "_source")
    p = chart(
        key,
        title,
        [(f.replace("_", " ").title(), "@" + f) for f in fields],
        y_range=[r["label"] for r in reversed(rows)],
        height=max(240, 70 + 28 * len(rows)),
        x_axis_label=axis,
    )
    p.hbar(y="label", right=measure, height=0.65, source=data, color=BLUE)
    p.x_range.start = 0
    p.ygrid.grid_line_color = None
    return column(
        p,
        grid(data, fields, key + "_table", min(240, 60 + len(rows) * 26)),
        sizing_mode="stretch_width",
    )


def timeline(key: str, title: str, rows: list[dict], label: str, y: str, axis: str):
    if not rows:
        return note("No dated observations.", key + "_empty")
    fields = list(rows[0])
    data = source(rows, fields, key + "_source")
    p = chart(
        key,
        title,
        [(f.title(), "@" + f) for f in fields],
        x_range=[r[label] for r in rows],
        height=295,
        y_axis_label=axis,
        x_axis_label="Month (UTC)",
    )
    p.vbar(x=label, top=y, width=0.7, source=data, color=TEAL)
    p.y_range.start = 0
    p.xaxis.major_label_orientation = 0.7
    return column(p, grid(data, fields, key + "_table", 145), sizing_mode="stretch_width")
