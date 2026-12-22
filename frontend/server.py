import logging
import signal
from pathlib import Path
from secrets import token_bytes
from urllib.parse import urlsplit

from bokeh.application import Application
from bokeh.application.handlers import ScriptHandler
from bokeh.server.server import Server
from tornado.ioloop import PeriodicCallback
from tornado.web import StaticFileHandler

from backend.core.config import Environment, get_settings
from backend.core.logging import configure_logging
from frontend.auth import Account, BrowserAuth, purge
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

    origin = urlsplit(settings.origin)
    if (
        not origin.hostname
        or origin.path
        or origin.query
        or origin.fragment
        or origin.username
        or origin.scheme not in ("http", "https")
        or (settings.environment == Environment.PRODUCTION and origin.scheme != "https")
    ):
        raise ValueError(
            "Configure PUBLIC_ORIGIN with the exact frontend origin (HTTPS in production)"
        )
    patterns = [
        (r"/account/(login|register|password|logout|expired|registered)", Account),
        (r"/calendar/(.*)", StaticFileHandler, {"path": str(Path(__file__).with_name("calendar"))}),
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
        allow_websocket_origin=[origin.netloc],
        auth_provider=BrowserAuth(),
        sign_sessions=True,
        secret_key=token_bytes(32),
        include_headers=[],
        include_cookies=[],
    )

    PeriodicCallback(purge, 60000).start()

    def request_stop(signum, frame) -> None:
        # Wake the event loop so its normal finally block can stop Bokeh.
        server.io_loop.add_callback_from_signal(server.io_loop.stop)

    signal.signal(signal.SIGTERM, request_stop)
    if hasattr(signal, "SIGBREAK"):
        signal.signal(signal.SIGBREAK, request_stop)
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
