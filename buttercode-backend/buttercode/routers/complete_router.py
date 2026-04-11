from __future__ import annotations

from fastapi import APIRouter

from buttercode.modes.complete import generate_completion
from buttercode.schemas import CompleteRequest

router = APIRouter(tags=["complete"])


@router.post("/complete")
async def complete_endpoint(request: CompleteRequest) -> dict[str, object]:
    return await generate_completion(request)
