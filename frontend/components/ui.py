"""Shared presentation for Bokeh's shadow-root widgets."""

from collections.abc import Callable
from typing import Any

from bokeh.document import Document
from bokeh.layouts import row
from bokeh.models import Button, ColumnDataSource, Div, LayoutDOM, Row
from bokeh.themes import Theme

FONT = "system-ui, -apple-system, 'Segoe UI', sans-serif"
FOCUS = ":focus-visible {outline:3px solid #1476bd!important;outline-offset:2px}"
BUTTON = (
    FOCUS
    + """
button.bk-btn {font:600 14px system-ui;min-height:36px;border-radius:7px;padding:7px 14px;
background:#fff;border:1px solid #becdd9;color:#203e59}
button.bk-btn:hover {background:#e8f2f7}
button.bk-btn-primary,button.bk-btn.active {background:#08675f;color:white;border-color:#08675f}
button.bk-btn-primary:hover,button.bk-btn.active:hover {background:#074e49}
button.bk-btn-danger {color:#932439;border-color:#dc9da6;background:#fff3f4}
button.bk-btn-danger:hover {color:white;background:#99253b}
button.bk-btn-warning {color:#744100;background:#fff3d4;border-color:#d6ac48}
button.bk-btn:disabled {background:#edf1f5;color:#596c7f;opacity:1;border-color:#dbe3eb}
:host(.metric) button.bk-btn {justify-content:flex-start;background:#fff;color:#18354c;
border:1px solid #cddbe5;border-left:4px solid #088579;white-space:normal;text-align:left;
font-size:15px;line-height:1.35}
:host(.metric) button.bk-btn:hover {background:#e7f6f3;border-color:#088579}
"""
)
TEXT = (
    FOCUS
    + """
:host {font:14px/1.5 system-ui;color:#415870;overflow-wrap:anywhere}
h2,h3 {color:#142f48;letter-spacing:-.02em;margin:4px 0}
h2 {font-size:25px} h3 {font-size:18px}
p {margin:8px 0} a {color:#075e74;font-weight:600}
table {border-collapse:collapse;width:100%} td,th {padding:7px;border-bottom:1px solid #d6e0e7;text-align:left}
:host(.panel) {background:white;border:1px solid #dbe5ed;border-radius:10px;padding:12px 18px}
:host(.notice) {position:sticky;top:0;z-index:5;padding:7px 12px;border-radius:6px;
background:#e2f4ef;color:#135b50;font-weight:600}
:host(.notice.success){position:static}
:host(.notice.info){position:static;background:#e6eef6;color:#24425c}
:host(.notice.error) {background:#ffedef;color:#8e2033;border-left:4px solid #ae3445}
:host(.notice.loading) {background:#e3effb;color:#124572}
"""
)
INPUT = (
    FOCUS
    + """
label {font:600 13px system-ui;color:#324d65}
.bk-input {font:14px system-ui;border:1px solid #aebfce;border-radius:6px;min-height:36px;
background:white;color:#182f42}
.bk-input:focus {border-color:#08746c;box-shadow:0 0 0 2px #c6e7e4}
"""
)
TABLE = """
:host {border:1px solid #cedae4;border-radius:8px;background:white}
.slick-header-column {background:#e6eef5!important;font:600 13px system-ui;color:#1b3d58}
.slick-cell {font:14px/30px system-ui;padding:0 7px;color:#213b52}
.slick-row.odd {background:#f4f8fa}
.slick-row:hover .slick-cell {background:#eff8f6}
.slick-cell.selected {background:#c4e9e3!important}
"""


def configure(doc: Document) -> None:
    doc.template = """{% block postamble %}
    <meta name="viewport" content="width=device-width,initial-scale=1">
    <style>html {background:#f4f7fa} body {max-width:1580px;margin:auto;padding:16px 3vw;
    font:14px system-ui;color:#18354c}
    @media(max-width:600px){body{padding:6px}}</style>
    {% endblock %}"""
    doc.theme = Theme(
        json={
            "attrs": {
                "Button": {"stylesheets": [BUTTON]},
                "Toggle": {"stylesheets": [BUTTON]},
                "Div": {"stylesheets": [TEXT]},
                "InputWidget": {"stylesheets": [INPUT]},
                "DataTable": {"stylesheets": [TABLE], "row_height": 32},
                "Row": {"styles": {"flex-wrap": "wrap", "align-items": "end"}},
            }
        }
    )


def identified(name: str) -> dict[str, Any]:
    return {"name": name, "html_attributes": {"data-testid": name.replace("_", "-")}}


def toolbar(*items: Any, **kwargs: Any) -> Row:
    return row(
        *items,
        sizing_mode="stretch_width",
        styles={"flex-wrap": "wrap", "align-items": "end"},
        **kwargs,
    )


def comparison(left: LayoutDOM, right: LayoutDOM) -> Row:
    """Let paired plots and panels stack before their axes become unreadable."""
    left.min_width = right.min_width = 320
    return row(
        left,
        right,
        sizing_mode="stretch_width",
        styles={"flex-wrap": "wrap", "align-items": "start"},
    )


def selection_actions(
    source: ColumnDataSource,
    single: list[Button],
    multiple: list[LayoutDOM],
    *,
    allowed: Callable[[int], bool] | None = None,
    clear: Callable[[], None] | None = None,
) -> None:
    def update(attr: str, old: list[int], new: list[int]) -> None:
        for control in single:
            control.disabled = len(new) != 1 or (allowed is not None and not allowed(new[0]))
        for control in multiple:
            control.disabled = not new
        if clear:
            clear()

    source.selected.on_change("indices", update)
    update("", [], source.selected.indices)


def empty(text: str, key: str) -> Div:
    return Div(text=text, css_classes=["panel"], sizing_mode="stretch_width", **identified(key))
