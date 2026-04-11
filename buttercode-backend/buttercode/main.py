from __future__ import annotations

import traceback
from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from buttercode import __version__
from buttercode.config import get_config
from buttercode.errors import ButterCodeError, map_status_to_error
from buttercode.models.router import test_provider_connection
from buttercode.routers.agent_router import router as agent_router
from buttercode.routers.ask_router import router as ask_router
from buttercode.routers.complete_router import router as complete_router
from buttercode.routers.config_router import router as config_router
from buttercode.routers.plan_router import router as plan_router


@asynccontextmanager
async def lifespan(app: FastAPI):
    cfg = get_config()
    provider = cfg.get("provider", "unknown")
    model = cfg.get("model", "unknown")

    try:
        await test_provider_connection(config_override={"provider": provider, "model": model})
        print(f"[ButterCode] Provider validation successful: {provider}/{model}")
    except ButterCodeError as exc:
        print(f"[ButterCode] Startup provider validation skipped: {exc.code} - {exc.message}")
    except Exception as exc:
        print(f"[ButterCode] Startup warning: {exc}")

    print("=" * 64)
    print("ButterCode backend started")
    print(f"Provider: {provider}")
    print(f"Model   : {model}")
    print("=" * 64)

    yield


app = FastAPI(title="ButterCode Backend", version=__version__, lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origin_regex=r"https?://(localhost|127\\.0\\.0\\.1)(:\\d+)?",
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(ask_router, prefix="/api/v1")
app.include_router(plan_router, prefix="/api/v1")
app.include_router(agent_router, prefix="/api/v1")
app.include_router(complete_router, prefix="/api/v1")
app.include_router(config_router, prefix="/api/v1")


@app.get("/health")
async def health() -> dict[str, object]:
    cfg = get_config()
    return {
        "status": "ok",
        "provider": cfg.get("provider", "unknown"),
        "model": cfg.get("model", "unknown"),
        "version": __version__,
    }


@app.exception_handler(ButterCodeError)
async def buttercode_error_handler(_: Request, exc: ButterCodeError) -> JSONResponse:
    return JSONResponse(status_code=exc.status_code, content=exc.to_dict())


@app.exception_handler(HTTPException)
async def http_exception_handler(_: Request, exc: HTTPException) -> JSONResponse:
    mapped = map_status_to_error(exc.status_code, str(exc.detail))
    return JSONResponse(status_code=mapped.status_code, content=mapped.to_dict())


@app.exception_handler(Exception)
async def unhandled_exception_handler(_: Request, exc: Exception) -> JSONResponse:
    traceback.print_exc()
    err = ButterCodeError(
        code="UNKNOWN",
        message=f"Internal server error: {exc}",
        suggestion="Check server logs for traceback details.",
        status_code=500,
    )
    return JSONResponse(status_code=500, content=err.to_dict())
