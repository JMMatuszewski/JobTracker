from collections.abc import Callable
from html import escape
from math import ceil

from bokeh.layouts import column
from bokeh.models import CheckboxGroup, Div, Select, Toggle

from frontend.api.session import SessionAPI
from frontend.components.downloads import download_channel
from frontend.components.editors import GROUPS, OFFER_STATUS, OPTIONS, build_editor
from frontend.components.offer_csv import download_csv, import_page
from frontend.components.suggestions import search_input
from frontend.components.ui import empty, identified, selection_actions, toolbar
from frontend.pages.dashboard import INDICATORS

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


def offers_page(
    api: SessionAPI,
    run: Callable,
    show: Callable,
    table: Callable,
    button: Callable,
    message: Div,
    *,
    focus: str = "",
) -> None:
    page = 0
    results = column(sizing_mode="stretch_width")
    download = download_channel()
    filters = {}
    choices = {}
    width = 164
    fields = [
        "id",
        "title",
        "company",
        "location",
        "status",
        "availability",
        "attractiveness",
        "chance",
        "publication_date",
        "expiration_date",
        "source",
        "english",
        "experience_years",
        "recruitment_mode",
        "url",
    ]
    columns = CheckboxGroup(
        labels=[k.replace("_", " ").title() for k in fields],
        active=list(range(8)),
        inline=True,
        stylesheets=[
            ".bk-input-group.bk-inline {display:grid;grid-template-columns:repeat(auto-fit,minmax(158px,1fr));gap:7px;color:#23455b;font:14px system-ui}"
        ],
        visible=False,
        sizing_mode="stretch_width",
        **identified("offer_columns"),
    )
    visibility = Toggle(label="Columns", **identified("toggle_columns"))
    visibility.on_change("active", lambda attr, old, new: setattr(columns, "visible", new))
    current_grid = None

    def configure_columns(attr, old, new):
        if not new:
            columns.active = [1]
            return
        if current_grid is not None:
            for index, col in enumerate(current_grid.columns):
                col.visible = index in new

    columns.on_change("active", configure_columns)

    def choose(key, title, options):
        return Select(
            name=key,
            title=title,
            options=options,
            value=options[0][0] if isinstance(options[0], tuple) else options[0],
            width=width,
            html_attributes={"data-testid": key},
        )

    deleted = Toggle(
        label="Show deleted", name="show_deleted", html_attributes={"data-testid": "show-deleted"}
    )
    size = choose("page_size", "Page size", ["10", "25", "50", "100"])
    sort = choose(
        "offer_sort",
        "Sort by",
        [
            ("newest", "Newest"),
            ("oldest", "Oldest"),
            ("title", "Title A to Z"),
            ("company", "Company A to Z"),
            ("expiration", "Expiry, earliest first"),
        ],
    )
    for key, title in (
        ("q", "Title or company"),
        ("location", "Location"),
        ("category", "Category"),
        ("seniority", "Seniority"),
        ("technology", "Technology"),
    ):
        widget = search_input("filter_" + key, title, [])
        widget.width = width
        filters[key] = widget
    for key, title, values in (
        ("status", "Application status", OFFER_STATUS),
        ("availability", "Availability", OPTIONS["availability"]),
        ("arrangement", "Work arrangement", GROUPS["work_arrangements"]),
        ("contract", "Contract type", ["B2B", "UoP", "UZ", "UoD", "Other"]),
    ):
        filters[key] = choose("filter_" + key, title, ["", *values])

    filters["focus"] = choose(
        "dashboard_focus",
        "Dashboard selection",
        [("", "All offers"), *[(k, v) for k, v in INDICATORS.items() if k != "total"]],
    )
    filters["focus"].value = focus

    def load(target=0):
        params = {k: w.value.strip() for k, w in filters.items()}
        params.update(deleted=deleted.active, sort=sort.value)
        limit = int(size.value)

        def ready(data):
            nonlocal page
            last = max(0, ceil(data["total"] / limit) - 1)
            if target > last:
                load(last)
                return
            page = target
            render(data["items"], data["total"], last, params)

        run(
            lambda: api.request(
                "GET",
                "job-offers",
                params=dict(params, offset=target * limit, limit=limit, paged=True),
            ),
            ready,
        )

    def clear():
        for widget in filters.values():
            widget.value = ""
        deleted.active = False
        sort.value = "newest"
        load()

    def main():
        def ready(data):
            choices.update(data)
            for key in ("location", "technology", "category", "seniority"):
                filters[key].completions = data[key]
            results.children = []
            show(
                Div(text="<h2>Job offers</h2>"),
                download,
                toolbar(
                    button("Add offer", edit, "primary"),
                    button("Import CSV", lambda: import_page(api, run, show, button, main)),
                    deleted,
                    visibility,
                ),
                columns,
                toolbar(
                    *filters.values(),
                    sort,
                    size,
                    button("Search", load, "primary"),
                    button("Clear filters", clear),
                    **identified("offer_filters"),
                ),
                results,
            )
            load(page)

        run(lambda: api.request("GET", "job-offers/suggestions"), ready)

    def edit(record=None):
        record = record or {}
        oid = record.get("id")

        def submit(payload):
            path = f"job-offers/{oid}" if oid else "job-offers"
            run(lambda: api.request("PUT" if oid else "POST", path, json=payload), lambda _: main())

        show(
            Div(text="<h2>Offer editor</h2>"),
            button("Back", main),
            build_editor(OFFER_FIELDS, record, submit, message, button, suggestions=choices),
        )

    def history(record):
        def ready(data):
            grid = table(data, ["status", "notes", "created_at"])[1]
            grid.html_attributes = {"data-testid": "offer-history"}
            show(Div(text="<h2>Status history</h2>"), button("Back", main), grid)

        run(lambda: api.request("GET", f"job-offers/{record['id']}/history"), ready)

    def duplicate(record):
        copy = dict(record, url="")
        copy.pop("id")
        edit(copy)

    def render(records, total, last, params):
        nonlocal current_grid
        trash = params["deleted"]
        source, grid = table(records, fields)
        current_grid = grid
        configure_columns("", [], columns.active)
        grid.height = min(430, 62 + 32 * len(records))
        grid.name = "job_offers_table"
        grid.html_attributes = {"data-testid": "job-offers-table"}
        grid.selectable = "checkbox"
        grid.sortable = False
        count = Div(
            text="0 selected",
            name="selected_count",
            html_attributes={"data-testid": "selected-count"},
        )
        confirm = column()

        def changed(attr, old, new):
            count.text = f"{len(new)} selected"
            confirm.children = []

        source.selected.on_change("indices", changed)

        def selection():
            rows = [records[i] for i in source.selected.indices if 0 <= i < len(records)]
            if not rows:
                message.text = "Select at least one offer on this page."
            return rows

        def single(callback):
            rows = selection()
            if len(rows) == 1:
                callback(rows[0])
            elif rows:
                message.text = "Select exactly one offer for this action."

        def export_selected():
            rows = selection()
            if rows:
                download_csv(
                    api, run, download, {"filters": params, "ids": [r["id"] for r in rows]}
                )

        def bulk(action, **values):
            rows = selection()
            if not rows:
                return
            payload = dict(ids=[r["id"] for r in rows], action=action, **values)

            def apply():
                run(
                    lambda: api.request("POST", "job-offers/bulk", json=payload),
                    lambda _: load(page),
                )

            if action in ("delete", "permanent"):
                text = (
                    f"Permanently delete {len(rows)} offers and their recruitment events and attachments? This cannot be reversed."
                    if action == "permanent"
                    else f"Move {len(rows)} offers to deleted records?"
                )
                confirm.children = [
                    Div(
                        text=escape(text),
                        html_attributes={"data-testid": "bulk-confirmation", "role": "alert"},
                    ),
                    toolbar(
                        button("Confirm delete", apply, "danger"),
                        button("Cancel", lambda: setattr(confirm, "children", [])),
                    ),
                ]
            else:
                apply()

        single_actions = [
            button("Edit", lambda: single(edit)),
            button("Duplicate", lambda: single(duplicate)),
            button("History", lambda: single(history)),
        ]
        if trash:
            bulk_actions = [
                button("Restore", lambda: bulk("restore")),
                button("Permanently delete", lambda: bulk("permanent"), "danger"),
            ]
        else:
            bulk_actions = [button("Delete", lambda: bulk("delete"), "danger")]
        status = choose("bulk_status", "New status", OFFER_STATUS)
        availability = choose("bulk_availability", "New availability", OPTIONS["availability"])
        updates = toolbar(
            status,
            button("Change status", lambda: bulk("status", status=status.value)),
            availability,
            button(
                "Change availability", lambda: bulk("availability", availability=availability.value)
            ),
            visible=not trash,
        )
        previous = button("Previous", lambda: load(page - 1))
        previous.disabled = page == 0
        following = button("Next", lambda: load(page + 1))
        following.disabled = page >= last
        scope = "Deleted" if trash else "Active list"
        selected_export = button("Export selected", export_selected)
        clear_selection = button("Clear selection", lambda: setattr(source.selected, "indices", []))
        select_page = button(
            "Select page", lambda: setattr(source.selected, "indices", list(range(len(records))))
        )
        select_page.disabled = not records
        selection_actions(
            source,
            single_actions,
            [*bulk_actions, *updates.children, selected_export, clear_selection],
        )
        results.children = [
            toolbar(
                previous,
                Div(
                    text=f"{scope} | {total} matching | Page {page + 1} of {last + 1} | {escape(dict(sort.options)[params['sort']])}",
                    name="page_info",
                    html_attributes={"data-testid": "page-info"},
                ),
                following,
            ),
            grid
            if records
            else empty("No matching offers. Clear the filters or add an offer.", "offers_empty"),
            toolbar(
                select_page,
                clear_selection,
                count,
                *single_actions,
                *bulk_actions,
            ),
            confirm,
            updates,
            Div(text="<h3>CSV export</h3>"),
            toolbar(
                button(
                    "Export all deleted" if trash else "Export all",
                    lambda: download_csv(api, run, download, {"filters": {"deleted": trash}}),
                ),
                button(
                    "Export filtered", lambda: download_csv(api, run, download, {"filters": params})
                ),
                selected_export,
            ),
        ]

    def invalidate(attr, old, new):
        nonlocal current_grid
        current_grid = None
        results.children = []
        message.text = "Apply the new filters with Search."

    for widget in (*filters.values(), size, sort):
        widget.on_change("value", invalidate)
    deleted.on_change("active", invalidate)
    main()
