from __future__ import annotations

from fastapi import APIRouter
from sse_starlette.sse import EventSourceResponse

from buttercode.modes.agent import agent_stream
from buttercode.schemas import AgentRequest

router = APIRouter(tags=["agent"])


@router.post("/agent")
async def agent_endpoint(request: AgentRequest) -> EventSourceResponse:
    return EventSourceResponse(agent_stream(request), media_type="text/event-stream")
