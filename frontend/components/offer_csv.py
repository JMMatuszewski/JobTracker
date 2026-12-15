import asyncio
import csv
from base64 import b64decode, b64encode
from collections.abc import Callable
from html import escape
from io import StringIO
from uuid import uuid4

from bokeh.layouts import column, row
from bokeh.models import Div, Select

from frontend.api.exceptions import APIError
from frontend.api.session import SessionAPI
from frontend.components.downloads import download_channel

MAX_BYTES = 5 * 1024 * 1024


def download_csv(api: SessionAPI, run: Callable, channel: Div, payload: dict | None = None) -> None:
    async def fetch():
        if payload is None:
            response = await api.response("GET", "job-offers/template")
            name = "job-offers-template.csv"
        else:
            response = await api.response("POST", "job-offers/export", json=payload, timeout=120)
            name = "job-offers.csv"
        return [name, b64encode(response.content).decode("ascii")]

    run(fetch, lambda data: setattr(channel, "tags", data))


def decode_csv(encoded: str) -> bytes:
    if len(encoded) > 6990508:
        raise APIError("CSV exceeds 5 MiB.")
    try:
        raw = b64decode(encoded, validate=True)
        if len(raw) > MAX_BYTES:
            raise APIError("CSV exceeds 5 MiB.")
        csv.field_size_limit(MAX_BYTES)
        reader = csv.reader(StringIO(raw.decode("utf-8-sig"), newline=""), strict=True)
        next(reader, None)
        for i, _ in enumerate(reader, 1):
            if i > 1000:
                raise APIError("CSV exceeds 1000 data rows.")
        return raw
    except UnicodeDecodeError:
        raise APIError("CSV must be UTF-8.") from None
    except ValueError, csv.Error:
        raise APIError("Malformed CSV.") from None


def import_page(
    api: SessionAPI, run: Callable, show: Callable, button: Callable, back: Callable
) -> None:
    download = download_channel()
    channel = Div(visible=False, name="csv_" + uuid4().hex)
    mode = Select(
        title="Import mode",
        options=[
            ("strict", "Strict - all rows must pass"),
            ("skip", "Skip invalid and duplicate rows"),
        ],
        value="strict",
        name="import_mode",
        html_attributes={"data-testid": "import-mode"},
    )
    result = column(sizing_mode="stretch_width")
    preview = None

    def display(report: dict, confirmed: bool):
        summary = " | ".join(
            f"{key.title()} {report[key]}"
            for key in ("total", "valid", "imported", "invalid", "duplicates")
        )
        content = [
            Div(
                text=f"<b>{'Import result' if confirmed else 'Preview'}</b><p>{summary}</p>",
                html_attributes={"data-testid": "import-result" if confirmed else "import-preview"},
            )
        ]
        if report["preview"]:
            rows = "".join(
                f"<tr><td>{item['row']}</td><td>{escape(item['title'])}</td><td>{escape(item['company'])}</td><td>{escape(item['url'])}</td></tr>"
                for item in report["preview"]
            )
            content.append(
                Div(
                    text=f"<p>First 20 valid rows</p><table><tr><th>Row</th><th>Title</th><th>Company</th><th>URL</th></tr>{rows}</table>"
                )
            )
        if report["errors"]:
            lines = "".join(
                f"<li>Row {err['row']} - {escape(err['error'])}</li>" for err in report["errors"]
            )
            content.append(
                Div(
                    text=f"<ul>{lines}</ul>",
                    height=180,
                    styles={"overflow": "auto"},
                    html_attributes={"data-testid": "import-errors"},
                )
            )
        if not confirmed:
            if report["valid"] and (mode.value == "skip" or not report["errors"]):
                content.append(button("Confirm import", confirm, "primary"))
            else:
                content.append(
                    Div(
                        text="No changes made. Correct the CSV or choose skip mode if there are valid rows."
                    )
                )
        result.children = content

    def update(attr, old, new):
        if preview:
            display(preview[1], False)

    mode.on_change("value", update)

    async def send(raw: bytes, confirmed: bool, choice: str):
        return await api.request(
            "POST",
            "job-offers/import",
            params={"confirm": confirmed, "mode": choice},
            files={"file": ("offers.csv", raw, "text/csv")},
            timeout=120,
        )

    def confirm():
        if not preview:
            return
        raw, report = preview
        choice = mode.value
        if choice == "strict" and report["errors"]:
            return

        def done(data):
            nonlocal preview
            preview = None
            display(data, True)

        run(lambda: send(raw, True, choice), done)

    def uploaded(attr, old, new):
        nonlocal preview
        if not new:
            return
        result.children = []
        preview = None
        if len(new) != 2 or not isinstance(new[1], str):
            channel.tags = []
            return

        async def validate():
            raw = await asyncio.to_thread(decode_csv, new[1])
            return raw, await send(raw, False, "strict")

        def done(data):
            nonlocal preview
            preview = data
            channel.tags = []
            display(data[1], False)

        run(validate, done, lambda _: setattr(channel, "tags", []))

    channel.on_change("tags", uploaded)
    show(
        Div(
            text="<h2>Import offers</h2>UTF-8 CSV with title, company and url. Maximum 1,000 data rows. Existing offers are never overwritten."
        ),
        row(
            button("Back to offers", back),
            button("Download template", lambda: download_csv(api, run, download)),
        ),
        mode,
        channel,
        download,
        Div(
            text=f'<iframe data-testid="csv-frame" title="CSV upload" src="/calendar/upload.html?csv#{channel.name}" style="width:100%;height:120px;border:0"></iframe>',
            stylesheets=[":host > div {width:100%;}"],
            height=125,
            sizing_mode="stretch_width",
        ),
        result,
    )
