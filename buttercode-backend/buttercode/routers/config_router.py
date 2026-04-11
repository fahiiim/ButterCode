from __future__ import annotations

from fastapi import APIRouter

from buttercode.config import get_available_models, get_config, save_config
from buttercode.models.router import reset_provider_cache, test_provider_connection
from buttercode.schemas import ConfigTestRequest, ConfigUpdateRequest

router = APIRouter(tags=["config"])


@router.get("/config")
async def get_config_endpoint() -> dict[str, object]:
    cfg = get_config()
    provider = cfg.get("provider", "zai")
    return {
        "config": cfg,
        "available_models": get_available_models(str(provider)),
    }


@router.post("/config")
async def update_config_endpoint(request: ConfigUpdateRequest) -> dict[str, object]:
    updates = request.model_dump(exclude_none=True)
    updated = save_config(updates)
    reset_provider_cache()
    return {
        "success": True,
        "config": updated,
        "available_models": get_available_models(str(updated.get("provider", "zai"))),
    }


@router.post("/config/test")
async def test_config_endpoint(request: ConfigTestRequest) -> dict[str, object]:
    override = request.model_dump(exclude_none=True)
    result = await test_provider_connection(config_override=override if override else None)
    return {
        "success": True,
        "result": result,
    }
