import logging
from typing import Any

import httpx
from pydantic import ValidationError

from backend.core.config import get_settings
from frontend.api.exceptions import (
    APIConnectionError,
    APIResponseError,
    APITimeoutError,
    APIValidationError,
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
        url = f"{self.base_url}/{endpoint.lstrip('/')}"

        logger.debug("Sending %s request to %s", method, url)

        try:
            async with httpx.AsyncClient(timeout=self.timeout) as client:
                response = await client.request(method, url, **kwargs)
                response.raise_for_status()

        except httpx.TimeoutException as exc:
            logger.warning("API request timed out: %s", url)
            raise APITimeoutError("Backend request timed out") from exc

        except httpx.HTTPStatusError as exc:
            logger.warning(
                "API returned HTTP %s",
                exc.response.status_code,
            )
            raise APIResponseError(exc.response.status_code) from exc

        except httpx.RequestError as exc:
            logger.warning("API communication failed: %s", url)
            raise APIConnectionError("Backend communication failed") from exc

        logger.debug(
            "API response received: HTTP %s",
            response.status_code,
        )

        return response

    async def get_health(self) -> HealthResponse:
        response = await self.request("GET", "/health")

        try:
            return HealthResponse.model_validate_json(response.content)

        except ValidationError as exc:
            logger.error("Invalid health response received")
            raise APIValidationError("Invalid backend response") from exc
