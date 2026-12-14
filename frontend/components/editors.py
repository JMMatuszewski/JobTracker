"""Structured Bokeh editors for offers and recruitment events."""

from bokeh.layouts import column, row
from bokeh.models import CheckboxGroup, Div, Select, TextAreaInput, TextInput

from frontend.components.event_times import TimeFields
from frontend.components.suggestions import Tags, search_input

OPTIONS = {
    "company_type": ["unknown", "direct employer", "recruitment agency", "outsourcing"],
    "english": ["", "A1", "A2", "B1", "B2", "C1", "C2"],
    "recruitment_mode": ["unknown", "online", "on-site", "mixed"],
    "mode": ["unknown", "online", "on-site", "mixed"],
    "availability": ["Unknown", "Active", "Expired", "Withdrawn"],
    "kind": ["other", "HR", "technical", "live coding", "task", "manager", "follow-up"],
    "attractiveness": ["", "1", "2", "3", "4", "5"],
    "chance": ["", "1", "2", "3", "4", "5"],
}
GROUPS = {
    "work_arrangements": ["on-site", "hybrid", "remote"],
    "employment_types": ["full-time", "part-time"],
}
OFFER_STATUS = [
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
EVENT_STATUS = ["scheduled", "in progress", "completed", "rescheduled", "cancelled", "missed"]


def build_editor(defaults, record, submit, message, button, *, offers=None, suggestions=None):
    suggestions = suggestions or {}
    offer_ids = {label: oid for oid, label in (offers or [])}
    widgets = {}
    fields = []
    contracts = []
    for key, default in defaults.items():
        value = record.get(key, default)
        title = key.replace("_", " ").title()
        if key == "contracts":
            continue
        if key in ("start", "end"):
            controls = TimeFields(key, value)
            widgets[key] = controls
            fields.append(controls.layout)
            continue
        if key == "offer_id":
            widget = search_input(
                key,
                "Job offer (search title or company)",
                list(offer_ids),
                dict(offers).get(str(value), ""),
            )
            widget.width = 470
            widget.min_characters = 0
        elif key in ("company", "client_company", "location"):
            widget = search_input(
                key,
                title,
                suggestions.get("location" if key == "location" else "company", []),
                value or "",
            )
        elif key in GROUPS:
            labels = GROUPS[key]
            widget = CheckboxGroup(
                labels=labels, active=[i for i, label in enumerate(labels) if label in value]
            )
            fields.append(Div(text=f"<b>{title}</b>"))
        elif key in OPTIONS or key == "status":
            options = OPTIONS.get(key) or (
                OFFER_STATUS if "contracts" in defaults else EVENT_STATUS
            )
            widget = Select(title=title, options=options, value=str(value or ""))
        elif isinstance(default, list):
            source = {"categories": "category", "seniorities": "seniority"}.get(key, "technology")
            tags = Tags(key, title, suggestions.get(source, []), value, message)
            widgets[key] = tags
            fields.append(tags.layout)
            continue
        elif key in ("description", "notes", "preparation", "feedback"):
            widget = TextAreaInput(title=title, value=str(value or ""), rows=4)
        else:
            widget = TextInput(title=title, value="" if value is None else str(value))
        widget.html_attributes = {"data-testid": "field-" + key}
        widget.name = key
        widgets[key] = widget
        fields.append(widget)
    if "required_technologies" in widgets:
        required = widgets["required_technologies"]
        optional = widgets["optional_technologies"]
        required.other = optional
        optional.other = required
    contract_panel = column(sizing_mode="stretch_width")

    def add_contract(data=None):
        data = data or {}
        controls = {}
        for key, options in {
            "kind": ["B2B", "UoP", "UZ", "UoD", "Other"],
            "currency": ["PLN", "EUR", "USD", "GBP"],
            "basis": ["gross", "net", "net+VAT"],
            "period": ["monthly", "hourly", "daily", "annual"],
        }.items():
            controls[key] = Select(
                title=key.title(), options=options, value=data.get(key, options[0]), width=120
            )
        for key in ("minimum", "maximum"):
            controls[key] = TextInput(
                title=key.title(),
                value=str(data[key]) if data.get(key) is not None else "",
                width=120,
            )

        def remove():
            contracts.remove(controls)
            contract_panel.children.remove(line)

        line = row(*controls.values(), button("Remove contract", remove))
        contracts.append(controls)
        contract_panel.children.append(line)

    def save():
        try:
            payload = {}
            for key, widget in widgets.items():
                default = defaults[key]
                if isinstance(widget, Tags):
                    if not widget.add():
                        return
                    value = list(widget.values)
                elif isinstance(widget, TimeFields):
                    try:
                        value = widget.iso()
                    except ValueError as exc:
                        message.text = str(exc)
                        return
                elif key in GROUPS:
                    value = [widget.labels[i] for i in widget.active]
                else:
                    value = (
                        widget.value if isinstance(widget, TextAreaInput) else widget.value.strip()
                    )
                    if key == "offer_id":
                        if value not in offer_ids:
                            message.text = "Job offer: Select a matching offer."
                            return
                        value = int(offer_ids[value])
                    elif key in ("attractiveness", "chance"):
                        try:
                            value = int(value) if value else None
                        except ValueError:
                            message.text = f"{widget.title}: Enter a whole number."
                            return
                    elif default is None and not value:
                        value = None
                payload[key] = value
            if "contracts" in defaults:
                payload["contracts"] = [
                    {key: widget.value.strip() or None for key, widget in item.items()}
                    for item in contracts
                ]
            submit(payload)
        except ValueError, TypeError:
            message.text = "Check the form values and try again."

    if "contracts" in defaults:
        for item in record.get("contracts", []):
            add_contract(item)
        fields.extend(
            [
                Div(text="<h3>Salary and contracts</h3>"),
                contract_panel,
                button("Add contract", lambda: add_contract()),
            ]
        )
    return column(*fields, button("Save", save, "primary"), sizing_mode="stretch_width")
