from bokeh.layouts import column, row
from bokeh.models import AutocompleteInput, Button, Div


def search_input(key: str, title: str, options: list[str], value: str = "") -> AutocompleteInput:
    return AutocompleteInput(
        name=key,
        title=title,
        completions=options,
        value=value,
        min_characters=1,
        max_completions=12,
        restrict=False,
        case_sensitive=False,
        search_strategy="includes",
        html_attributes={"data-testid": "field-" + key},
    )


class Tags:
    """One local autocomplete plus individual removal controls per list field."""

    def __init__(self, key: str, title: str, options: list[str], initial: list[str], message: Div):
        self.key = key
        self.values = list(initial)
        self.message = message
        self.other: Tags | None = None
        self.search = search_input(key, title, options)
        add = Button(
            label="Add", name="add_" + key, html_attributes={"data-testid": "add-" + key}, width=70
        )
        add.on_click(self.add)
        self.items = column(name=key + "_items")
        self.layout = column(row(self.search, add), self.items)
        self.render()

    def render(self) -> None:
        def make_item(index: int, name: str) -> Button:
            item = Button(
                label=f"Remove {name}",
                name=f"remove_{self.key}_{index}",
                html_attributes={"data-testid": f"{self.key}-item-{index}"},
            )

            def remove():
                self.values.remove(name)
                self.render()

            item.on_click(remove)
            return item

        self.items.children = [make_item(i, v) for i, v in enumerate(self.values)]

    def add(self) -> bool:
        value = self.search.value.strip()
        if "technologies" in self.key:
            value = " ".join(value.split())
        if not value:
            return True
        if self.other and value.casefold() in {v.casefold() for v in self.other.values}:
            self.message.text = "A technology cannot be both required and optional."
            return False
        if value.casefold() not in {v.casefold() for v in self.values}:
            self.values.append(value)
            self.render()
        self.search.value = ""
        return True
