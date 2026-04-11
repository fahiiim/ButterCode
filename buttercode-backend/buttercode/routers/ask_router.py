from __future__ import annotations

from fastapi import APIRouter
from sse_starlette.sse import EventSourceResponse

from buttercode.modes.ask import ask_stream
from buttercode.schemas import AskRequest

router = APIRouter(tags=["ask"])


@router.post("/ask")
async def ask_endpoint(request: AskRequest) -> EventSourceResponse:
    return EventSourceResponse(ask_stream(request), media_type="text/event-stream")
