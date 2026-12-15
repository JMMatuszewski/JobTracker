import asyncio
from dataclasses import dataclass, field
from time import time
from typing import Any

import httpx

from backend.core.config import get_settings
from frontend.api.client import send
from frontend.api.exceptions import APIResponseError, APIValidationError


@dataclass(repr=False)
class Credentials:
    access: str
    refresh: str
    expires: float
    lock: asyncio.Lock = field(default_factory=asyncio.Lock)
    documents: set[str] = field(default_factory=set)

    @property
    def valid(self) -> bool:
        return bool(self.refresh) and time() < self.expires

    def clear(self) -> None:
        self.access = self.refresh = ""


class SessionAPI:
    def __init__(self, credentials: Credentials | None = None) -> None:
        settings = get_settings()
        self.credentials = credentials
        self.client = httpx.AsyncClient(
            base_url=settings.api_url + "/", timeout=settings.api_request_timeout, trust_env=False
        )

    async def response(self, method: str, path: str, **kwargs: Any) -> httpx.Response:
        path = path.lstrip("/")
        state = self.credentials
        if state is None:
            return await send(self.client, method, path, **kwargs)
        # One lock per browser login, including logout. Different documents
        # have independent transports and always use the latest credential pair.
        headers = httpx.Headers(kwargs.pop("headers", None))
        async with state.lock:
            if not state.valid:
                raise APIResponseError(401, "Session ended. Please sign in again.")
            try:
                if path == "auth/logout":
                    return await send(
                        self.client, method, path, headers={"Cookie": f"jt_refresh={state.refresh}"}
                    )
                for attempt in range(2):
                    try:
                        return await send(
                            self.client,
                            method,
                            path,
                            headers={**headers, "Cookie": f"jt_access={state.access}"},
                            **kwargs,
                        )
                    except APIResponseError as exc:
                        if exc.status_code != 401 or attempt:
                            raise
                        rotated = await send(
                            self.client,
                            "POST",
                            "auth/refresh",
                            headers={"Cookie": f"jt_refresh={state.refresh}"},
                        )
                        if state.valid:
                            state.access = rotated.cookies["jt_access"]
                            state.refresh = rotated.cookies["jt_refresh"]
                        else:
                            raise
            except APIResponseError as exc:
                if exc.status_code == 401:
                    state.clear()
                raise
            finally:
                self.client.cookies.clear()
        raise RuntimeError("Unexpected retry state")

    async def request(self, method: str, path: str, **kwargs: Any) -> Any:
        response = await self.response(method, path, **kwargs)
        try:
            return response.json() if response.content else None
        except ValueError:
            raise APIValidationError("Unexpected response from the server.") from None
