import logging
import re
from typing import Any

import httpx
from pydantic import ValidationError

from backend.core.config import get_settings
from frontend.api.errors import OVERLAP, response_error
from frontend.api.exceptions import (
    APIConnectionError,
    APIResponseError,
    APITimeoutError,
    APIValidationError,
    ScheduleOverlap,
)
from shared.schemas import HealthResponse

logger = logging.getLogger(__name__)


class APIClient:
    def __init__(self) -> None:
        settings = get_settings()

        self.base_url = settings.api_url
        self.timeout = settings.api_request_timeout

    async def request(
        self,
        method: str,
        endpoint: str,
        **kwargs: Any,
    ) -> httpx.Response:
        async with httpx.AsyncClient(base_url=self.base_url + "/", timeout=self.timeout) as client:
            return await send(client, method, endpoint.lstrip("/"), **kwargs)

    async def get_health(self) -> HealthResponse:
        response = await self.request("GET", "/health")

        try:
            return HealthResponse.model_validate_json(response.content)

        except ValidationError as exc:
            logger.error("Invalid health response received")
            raise APIValidationError("Invalid backend response") from exc


async def send(client: httpx.AsyncClient, method: str, path: str, **kwargs: Any) -> httpx.Response:
    # Exclude query parameters and dynamic IDs, including session UUIDs.
    endpoint = re.sub(r"/[0-9a-fA-F-]+(?=/|$)", "/{id}", path.partition("?")[0])
    try:
        kwargs["headers"] = {**kwargs.get("headers", {}), "X-JobTracker": "api"}
        response = await client.request(method, path, **kwargs)
    except httpx.TimeoutException:
        logger.warning("%s %s timed out", method, endpoint)
        raise APITimeoutError("Connection timed out. Please try again.") from None
    except httpx.RequestError:
        logger.warning("%s %s connection failed", method, endpoint)
        raise APIConnectionError("Cannot connect to the server. Please try again.") from None
    if not response.is_success:
        message = response_error(response)
        logger.warning("%s %s HTTP %d: %s", method, endpoint, response.status_code, message)
        error = ScheduleOverlap if message == OVERLAP else APIResponseError
        raise error(response.status_code, message)
    logger.debug("%s %s HTTP %d", method, endpoint, response.status_code)
    return response
