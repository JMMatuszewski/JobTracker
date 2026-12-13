import logging
from html import escape

from bokeh.document import without_document_lock
from bokeh.io import curdoc
from bokeh.layouts import Column, column
from bokeh.models import Button, Div

from backend.core.config import get_settings
from frontend.api.client import APIClient
from frontend.api.exceptions import APIError

logger = logging.getLogger("frontend.main")


def create_layout() -> Column:
    settings = get_settings()
    document = curdoc()
    api_client = APIClient()

    title = Div(
        text=f"<h1>{escape(settings.app_name)}</h1>",
    )

    subtitle = Div(
        text="<h3>Job Application Manager</h3>",
    )

    environment = Div(
        text=f"<p>Environment: {settings.environment.value}</p>",
    )

    status = Div(
        text="<p>Backend status: Not checked</p>",
        name="backend_status",
    )

    button = Button(
        label="Check backend connection",
        button_type="primary",
        width=250,
        name="check_backend_button",
    )

    def update_status(message: str, success: bool) -> None:
        color = "green" if success else "red"

        status.text = f'<p style="color: {color}">{escape(message)}</p>'

        button.disabled = False

    @without_document_lock
    async def check_backend() -> None:
        try:
            health = await api_client.get_health()

            message = (
                f"Backend status: {health.status} | "
                f"{health.application} | "
                f"Version: {health.version}"
            )

            success = health.status == "ok"

            logger.info("Backend health check completed")

        except APIError as exc:
            message = f"Backend unavailable: {exc}"
            success = False

            logger.warning("Backend health check failed: %s", exc)

        document.add_next_tick_callback(lambda: update_status(message, success))

    def on_check_backend() -> None:
        button.disabled = True
        status.text = "<p>Checking backend connection...</p>"

        document.add_next_tick_callback(check_backend)

    button.on_click(on_check_backend)

    return column(
        title,
        subtitle,
        environment,
        button,
        status,
        sizing_mode="stretch_width",
    )


def initialize_document() -> None:
    settings = get_settings()

    document = curdoc()
    document.title = settings.app_name
    document.add_root(create_layout())

    logger.info("Frontend document initialized")


initialize_document()
