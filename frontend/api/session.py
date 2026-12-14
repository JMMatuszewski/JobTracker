from typing import Any

import httpx

from backend.core.config import get_settings
from frontend.api.client import send
from frontend.api.exceptions import APIResponseError, APIValidationError


class SessionAPI:
    def __init__(self) -> None:
        settings = get_settings()
        self.client = httpx.AsyncClient(
            base_url=settings.api_url + "/", timeout=settings.api_request_timeout
        )

    async def response(self, method: str, path: str, **kwargs: Any) -> httpx.Response:
        path = path.lstrip("/")
        try:
            response = await send(self.client, method, path, **kwargs)
        except APIResponseError as exc:
            if exc.status_code != 401 or path.startswith("auth/"):
                raise
            await send(self.client, "POST", "auth/refresh")
            response = await send(self.client, method, path, **kwargs)
        return response

    async def request(self, method: str, path: str, **kwargs: Any) -> Any:
        response = await self.response(method, path, **kwargs)
        try:
            return response.json() if response.content else None
        except ValueError:
            raise APIValidationError("Unexpected response from the server.") from None
