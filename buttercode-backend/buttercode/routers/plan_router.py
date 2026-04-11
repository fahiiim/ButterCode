from __future__ import annotations

from fastapi import APIRouter

from buttercode.modes.plan import generate_plan
from buttercode.schemas import PlanRequest

router = APIRouter(tags=["plan"])


@router.post("/plan")
async def plan_endpoint(request: PlanRequest) -> dict[str, object]:
    return await generate_plan(request)
