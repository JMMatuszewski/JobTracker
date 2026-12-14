import logging
from pathlib import Path

from bokeh.application import Application
from bokeh.application.handlers import ScriptHandler
from bokeh.server.server import Server
from tornado.web import StaticFileHandler

from backend.core.config import get_settings
from backend.core.logging import configure_logging
from frontend.pages.playground.handlers import PlaygroundNetwork, PlaygroundPage, PlaygroundPopup

logger = logging.getLogger(__name__)


def main() -> None:
    settings = get_settings()

    configure_logging("frontend")

    application = Application(
        ScriptHandler(
            filename=str(Path(__file__).with_name("main.py")),
        )
    )

    patterns = [
        (r"/calendar/(.*)", StaticFileHandler, {"path": str(Path(__file__).with_name("calendar"))})
    ]
    if settings.playground_enabled:
        patterns += [
            (r"/playground/?", PlaygroundPage),
            (r"/playground/popup", PlaygroundPopup),
            (r"/playground/network", PlaygroundNetwork),
        ]

    server = Server(
        {"/": application},
        extra_patterns=patterns,
        address=settings.frontend_host,
        port=settings.frontend_port,
        allow_websocket_origin=[
            f"{settings.frontend_host}:{settings.frontend_port}",
        ],
    )

    server.start()

    logger.info("Frontend server started at %s", settings.frontend_url)

    try:
        server.io_loop.start()
    except KeyboardInterrupt:
        logger.info("Frontend shutdown requested")
    finally:
        server.stop()
        logger.info("Frontend server stopped")


if __name__ == "__main__":
    main()
