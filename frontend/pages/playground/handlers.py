from pathlib import Path

import httpx
from tornado.web import RequestHandler

from backend.core.config import get_settings


class PlaygroundPage(RequestHandler):
    def get(self) -> None:
        self.set_header("Content-Type", "text/html; charset=utf-8")
        self.write(Path(__file__).with_name("index.html").read_text(encoding="utf-8"))


class PlaygroundPopup(RequestHandler):
    def get(self) -> None:
        self.set_header("Content-Type", "text/html; charset=utf-8")
        self.write("<!doctype html><title>Playground popup</title><h1>Popup window</h1>")


class PlaygroundNetwork(RequestHandler):
    async def get(self) -> None:
        settings = get_settings()
        params = {
            key: self.get_argument(key)
            for key in ("code", "delay", "page", "empty", "invalid")
            if key in self.request.arguments
        }
        try:
            async with httpx.AsyncClient(timeout=15) as client:
                response = await client.get(
                    f"{settings.api_url}/playground/response", params=params
                )
        except httpx.RequestError:
            self.set_status(502)
            self.write({"detail": "Backend unavailable"})
            return
        self.set_status(response.status_code)
        self.set_header("Content-Type", "application/json")
        self.write(response.content)
