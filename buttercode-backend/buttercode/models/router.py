from __future__ import annotations

import asyncio
from hashlib import sha1
from typing import Any

from buttercode.config import PROVIDER_DEFAULT_MODELS, get_config
from buttercode.errors import ButterCodeError
from buttercode.models.base import LLMProvider
from buttercode.models.groq import GroqProvider
from buttercode.models.ollama import OllamaProvider
from buttercode.models.openrouter import OpenRouterProvider
from buttercode.models.together import TogetherProvider
from buttercode.models.zai import ZAIProvider

PROVIDER_CLASSES: dict[str, type[LLMProvider]] = {
    "zai": ZAIProvider,
    "groq": GroqProvider,
    "together": TogetherProvider,
    "ollama": OllamaProvider,
    "openrouter": OpenRouterProvider,
}

REQUIRES_API_KEY = {"zai", "groq", "together", "openrouter"}
_PROVIDER_CACHE: dict[str, LLMProvider] = {}


def _merged_config(config_override: dict[str, Any] | None = None) -> dict[str, Any]:
    cfg = get_config().copy()
    if config_override:
        cfg.update(config_override)
    cfg["provider"] = str(cfg.get("provider", "zai")).lower()
    return cfg


def _provider_cache_key(provider_name: str, cfg: dict[str, Any]) -> str:
    api_key = str(cfg.get("api_key", ""))
    key_fingerprint = sha1(api_key.encode("utf-8")).hexdigest()[:10]
    model = str(cfg.get("model", ""))
    return f"{provider_name}:{model}:{key_fingerprint}"


def _provider_order(cfg: dict[str, Any], allow_fallback: bool = True) -> list[str]:
    primary = str(cfg.get("provider", "zai")).lower()
    order = [primary]
    if allow_fallback:
        for provider in cfg.get("fallback_providers", []):
            p = str(provider).lower()
            if p not in order:
                order.append(p)
    return [p for p in order if p in PROVIDER_CLASSES]


def _build_provider(provider_name: str, cfg: dict[str, Any]) -> LLMProvider:
    provider_cfg = cfg.copy()
    provider_cfg["provider"] = provider_name
    provider_cfg["model"] = provider_cfg.get("model") or PROVIDER_DEFAULT_MODELS.get(provider_name, "")

    provider_cls = PROVIDER_CLASSES[provider_name]
    return provider_cls(provider_cfg)


def get_provider(config_override: dict[str, Any] | None = None, allow_fallback: bool = True) -> LLMProvider:
    cfg = _merged_config(config_override)
    primary_provider = str(cfg.get("provider", "zai")).lower()

    last_error: ButterCodeError | None = None
    for provider_name in _provider_order(cfg, allow_fallback=allow_fallback):
        provider_cfg = cfg.copy()
        provider_cfg["provider"] = provider_name

        if provider_name != primary_provider:
            provider_cfg["model"] = PROVIDER_DEFAULT_MODELS.get(provider_name, "")

        if provider_name in REQUIRES_API_KEY and not str(provider_cfg.get("api_key", "")).strip():
            last_error = ButterCodeError(
                code="API_KEY_INVALID",
                message=f"Provider '{provider_name}' requires an API key.",
                suggestion="Set API key in buttercode config or choose ollama.",
                status_code=401,
            )
            continue

        cache_key = _provider_cache_key(provider_name, provider_cfg)
        cached = _PROVIDER_CACHE.get(cache_key)
        if cached is not None:
            return cached

        try:
            provider = _build_provider(provider_name, provider_cfg)
            _PROVIDER_CACHE[cache_key] = provider
            return provider
        except ButterCodeError as exc:
            last_error = exc
            continue
        except Exception as exc:
            last_error = ButterCodeError(
                code="UNKNOWN",
                message=f"Failed to initialize provider '{provider_name}': {exc}",
                suggestion="Check provider credentials and retry.",
                status_code=500,
            )

    raise last_error or ButterCodeError(
        code="PROVIDER_OFFLINE",
        message="No available provider could be initialized.",
        suggestion="Set a valid provider/model/api key in config.",
        status_code=503,
    )


def reset_provider_cache() -> None:
    _PROVIDER_CACHE.clear()


async def test_provider_connection(config_override: dict[str, Any] | None = None) -> dict[str, Any]:
    provider = get_provider(config_override=config_override, allow_fallback=True)
    try:
        result = await asyncio.wait_for(
            provider.chat(
                messages=[{"role": "user", "content": "Reply with: ok"}],
                temperature=0.0,
                max_tokens=1,
                stream=False,
            ),
            timeout=15.0,
        )
        return {
            "ok": True,
            "provider": provider.config.get("provider"),
            "model": provider.model,
            "response": str(result),
        }
    except asyncio.TimeoutError as exc:
        raise ButterCodeError(
            code="TIMEOUT",
            message="Provider test request timed out.",
            suggestion="Try again, or switch to a faster provider.",
            status_code=504,
        ) from exc
