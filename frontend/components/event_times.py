from datetime import UTC, datetime
from zoneinfo import ZoneInfo

from bokeh.layouts import row
from bokeh.models import DatePicker, Select

ZONE = ZoneInfo("Europe/Warsaw")


def local(value: str) -> datetime:
    return datetime.fromisoformat(value).astimezone(ZONE)


def display(value: str) -> str:
    return local(value).strftime("%Y-%m-%d %H:%M:%S %Z")


class TimeFields:
    def __init__(self, key: str, value: str) -> None:
        dt = local(value)
        self.label = key.title()
        self.day = DatePicker(
            name=key + "_date", title=self.label + " date *", value=dt.date(), width=160
        )

        def unit(name: str, count: int, value: int) -> Select:
            return Select(
                name=f"{key}_{name}",
                title=name.title(),
                width=78,
                options=[f"{i:02}" for i in range(count)],
                value=f"{value:02}",
            )

        # Keep wall-clock units out of browser Date / epoch conversions.
        self.hour = unit("hour", 24, dt.hour)
        self.minute = unit("minute", 60, dt.minute)
        self.second = unit("second", 60, dt.second)
        self.original = dt
        self.fold = Select(
            name=key + "_fold",
            title="Repeated hour",
            options=[("0", "First (summer)"), ("1", "Second (winter)")],
            value=str(dt.fold),
            width=155,
        )
        for widget in (self.day, self.hour, self.minute, self.second, self.fold):
            widget.html_attributes = {"data-testid": widget.name}
        self.day.on_change("value", self.update)
        self.hour.on_change("value", self.update)
        self.update("", None, None)
        self.layout = row(self.day, self.hour, self.minute, self.second, self.fold)

    def wall(self) -> datetime:
        try:
            wall = datetime.fromisoformat(
                f"{self.day.value}T{self.hour.value}:{self.minute.value}:{self.second.value}"
            )
            if wall == self.original.replace(tzinfo=None, microsecond=0):
                return wall.replace(microsecond=self.original.microsecond)
            return wall
        except ValueError:
            raise ValueError(f"{self.label}: Choose a date and time.") from None

    def update(self, attr: str, old: object, new: object) -> None:
        try:
            wall = self.wall()
        except ValueError:
            self.fold.visible = False
            return
        self.fold.visible = (
            wall.replace(tzinfo=ZONE, fold=0).utcoffset()
            > wall.replace(tzinfo=ZONE, fold=1).utcoffset()
        )

    def iso(self) -> str:
        wall = self.wall()
        instant = wall.replace(tzinfo=ZONE, fold=int(self.fold.value)).astimezone(UTC)
        if instant.astimezone(ZONE).replace(tzinfo=None) != wall:
            raise ValueError(
                f"{self.label}: This time does not exist in Warsaw. Choose another hour."
            )
        return instant.isoformat()
