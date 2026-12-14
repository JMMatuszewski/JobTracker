import asyncio
from typing import Annotated

from fastapi import APIRouter, HTTPException, Query

from backend.core.config import get_settings

router = APIRouter(tags=["Playground"])


@router.get("/playground/response")
async def response(
    code: int = 200,
    delay: Annotated[float, Query(ge=0, le=10)] = 0,
    page: Annotated[int, Query(ge=1, le=10000)] = 1,
    empty: bool = False,
    invalid: bool = False,
):
    if not get_settings().playground_enabled:
        raise HTTPException(404)
    await asyncio.sleep(delay)
    if code in (400, 401, 403, 404, 422, 429, 500):
        raise HTTPException(code, "Controlled playground error")
    if code != 200:
        raise HTTPException(400, "Unsupported code")
    if invalid:
        return {"items": "invalid", "page": None}
    return {
        "items": []
        if empty
        else [{"id": i, "name": f"Item {i}"} for i in range((page - 1) * 5 + 1, page * 5 + 1)],
        "page": page,
    }
