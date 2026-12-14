from base64 import b64decode, b64encode
from collections.abc import Callable
from html import escape
from uuid import uuid4

from bokeh.layouts import column, row
from bokeh.models import CustomJS, Div

from frontend.api.session import SessionAPI

DOWNLOAD = """
const [name, encoded] = cb_obj.tags;
if (name) {
    const bytes = Uint8Array.from(atob(encoded), c => c.charCodeAt(0));
    const link = document.createElement('a');
    link.href = URL.createObjectURL(new Blob([bytes], {type:'application/octet-stream'}));
    link.download = name;
    link.click();
    setTimeout(() => URL.revokeObjectURL(link.href), 30000);
    cb_obj.tags = [];
}
"""


def attachment_panel(eid: int, api: SessionAPI, run: Callable, button: Callable, message: Div):
    path = f"recruitment/{eid}/attachments"
    files = column(sizing_mode="stretch_width")
    confirm = column()
    download = Div(visible=False)
    download.js_on_change("tags", CustomJS(code=DOWNLOAD))
    upload = Div(name="upload_channel_" + uuid4().hex, visible=False)

    def load():
        run(lambda: api.request("GET", path), render)

    def upload_file(attr, old, new):
        if not new:
            return
        if (
            len(new) != 2
            or not all(isinstance(part, str) for part in new)
            or len(new[1]) > 13981016
        ):
            message.text = "Invalid upload. Maximum size is 10 MiB."
            upload.tags = []
            return
        name, encoded = new

        async def send():
            return await api.request(
                "POST",
                path,
                files={
                    "file": (name, b64decode(encoded, validate=True), "application/octet-stream")
                },
            )

        def done(_):
            upload.tags = []
            load()

        def failed(_):
            upload.tags = []

        run(send, done, failed)

    upload.on_change("tags", upload_file)

    def file_row(item):
        url = f"{path}/{item['id']}"
        name = item["filename"]

        def fetch():
            async def read():
                response = await api.response("GET", url)
                return [name, b64encode(response.content).decode("ascii")]

            run(read, lambda data: setattr(download, "tags", data))

        def cancel():
            confirm.children = []

        def remove():
            def done(_):
                cancel()
                load()

            run(lambda: api.request("DELETE", url), done)

        def ask():
            confirm.children = [
                Div(text=f"Delete {escape(name)}?", name="attachment_confirmation"),
                row(
                    button("Confirm attachment deletion", remove, "danger"),
                    button("Cancel", cancel),
                ),
            ]

        actions = [button("Download", fetch), button("Delete attachment", ask, "danger")]
        for action in actions:
            action.html_attributes = {"data-testid": f"{action.name}-{item['id']}"}
        return row(
            Div(text=escape(name), width=230, styles={"overflow-wrap": "anywhere"}), *actions
        )

    def render(items):
        files.children = [file_row(item) for item in items] or [Div(text="No attachments yet.")]

    load()
    return column(
        Div(text="<h3>Attachments</h3>"),
        upload,
        download,
        Div(
            stylesheets=[":host > div {width:100%;}"],
            text=f'<iframe title="Upload attachment" src="/calendar/upload.html#{upload.name}" style="border:0;width:100%;height:90px"></iframe>',
            height=94,
            sizing_mode="stretch_width",
        ),
        confirm,
        files,
        sizing_mode="stretch_width",
    )
