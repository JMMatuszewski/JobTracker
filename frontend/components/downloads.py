from bokeh.models import CustomJS, Div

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


def download_channel() -> Div:
    download = Div(visible=False)
    download.js_on_change("tags", CustomJS(code=DOWNLOAD))
    return download
