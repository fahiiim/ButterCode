from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any

CONFIG_DIR = Path.home() / ".buttercode"
CONFIG_PATH = CONFIG_DIR / "config.json"

SUPPORTED_PROVIDERS = {"zai", "groq", "together", "ollama", "openrouter"}

PROVIDER_DEFAULT_MODELS: dict[str, str] = {
    "zai": "glm-5",
    "groq": "llama-3.3-70b-versatile",
    "together": "Qwen/Qwen2.5-Coder-32B-Instruct",
    "ollama": "qwen2.5-coder:7b",
    "openrouter": "anthropic/claude-3.5-sonnet",
}

PROVIDER_MODELS: dict[str, list[str]] = {
    "zai": ["glm-5"],
    "groq": [
        "llama-3.3-70b-versatile",
        "llama-3.1-8b-instant",
        "mixtral-8x7b-32768",
        "gemma2-9b-it",
    ],
    "together": [
        "deepseek-ai/DeepSeek-V3",
        "deepseek-ai/DeepSeek-R1",
        "meta-llama/Llama-3.3-70B-Instruct-Turbo",
        "Qwen/Qwen2.5-Coder-32B-Instruct",
        "codellama/CodeLlama-70b-Instruct-hf",
    ],
    "ollama": [
        "deepseek-coder-v2",
        "codellama:7b",
        "qwen2.5-coder:7b",
        "llama3.2:3b",
        "phi4",
    ],
    "openrouter": [
        "anthropic/claude-3.5-sonnet",
        "google/gemini-flash-1.5",
        "meta-llama/llama-3.1-405b-instruct",
    ],
}

DEFAULT_CONFIG: dict[str, Any] = {
    "provider": "zai",
    "model": "glm-5",
    "api_key": "",
    "temperature": 0.7,
    "max_tokens": 2048,
    "stream": True,
    "thinking_mode": True,
    "server_port": 8765,
    "server_host": "127.0.0.1",
    "fallback_providers": ["groq", "together", "openrouter", "ollama"],
}


def _ensure_config_dir() -> None:
    CONFIG_DIR.mkdir(parents=True, exist_ok=True)


def _validate_provider(provider: str | None) -> str:
    if not provider:
        return DEFAULT_CONFIG["provider"]
    provider = provider.strip().lower()
    if provider not in SUPPORTED_PROVIDERS:
        return DEFAULT_CONFIG["provider"]
    return provider


def _normalize_model(provider: str, model: str | None) -> str:
    if model and str(model).strip():
        candidate = str(model).strip()
        # Common interactive typo: entering yes/y at model prompt.
        if candidate.lower() in {"y", "yes"}:
            return PROVIDER_DEFAULT_MODELS.get(provider, DEFAULT_CONFIG["model"])
        return candidate
    return PROVIDER_DEFAULT_MODELS.get(provider, DEFAULT_CONFIG["model"])


def _normalize_config(raw: dict[str, Any]) -> dict[str, Any]:
    config = DEFAULT_CONFIG.copy()
    config.update(raw or {})

    provider = _validate_provider(config.get("provider"))
    config["provider"] = provider
    config["model"] = _normalize_model(provider, config.get("model"))

    if provider != "ollama" and not isinstance(config.get("api_key"), str):
        config["api_key"] = ""

    config["temperature"] = float(config.get("temperature", DEFAULT_CONFIG["temperature"]))
    config["max_tokens"] = int(config.get("max_tokens", DEFAULT_CONFIG["max_tokens"]))
    config["stream"] = bool(config.get("stream", DEFAULT_CONFIG["stream"]))
    config["thinking_mode"] = bool(config.get("thinking_mode", DEFAULT_CONFIG["thinking_mode"]))
    config["server_port"] = int(config.get("server_port", DEFAULT_CONFIG["server_port"]))
    config["server_host"] = str(config.get("server_host", DEFAULT_CONFIG["server_host"]))

    fallback = config.get("fallback_providers", DEFAULT_CONFIG["fallback_providers"])
    if not isinstance(fallback, list):
        fallback = DEFAULT_CONFIG["fallback_providers"]
    config["fallback_providers"] = [
        p for p in (str(x).strip().lower() for x in fallback) if p in SUPPORTED_PROVIDERS and p != provider
    ]

    return config


def _apply_env_overrides(config: dict[str, Any]) -> dict[str, Any]:
    overridden = config.copy()
    env_provider = os.getenv("BUTTERCODE_PROVIDER")
    env_api_key = os.getenv("BUTTERCODE_API_KEY")

    if env_provider:
        overridden["provider"] = _validate_provider(env_provider)
        overridden["model"] = _normalize_model(overridden["provider"], overridden.get("model"))

    if env_api_key:
        overridden["api_key"] = env_api_key

    return overridden


def _write_config_file(config: dict[str, Any]) -> None:
    _ensure_config_dir()
    with CONFIG_PATH.open("w", encoding="utf-8") as f:
        json.dump(config, f, indent=4)


def _read_config_file() -> dict[str, Any]:
    if not CONFIG_PATH.exists():
        config = _normalize_config(DEFAULT_CONFIG)
        _write_config_file(config)
        return config

    try:
        with CONFIG_PATH.open("r", encoding="utf-8") as f:
            loaded = json.load(f)
    except (json.JSONDecodeError, OSError):
        loaded = DEFAULT_CONFIG.copy()

    config = _normalize_config(loaded)
    _write_config_file(config)
    return config


def get_config() -> dict[str, Any]:
    """Load config from ~/.buttercode/config.json with env overrides."""
    base = _read_config_file()
    return _apply_env_overrides(base)


def save_config(updates: dict[str, Any]) -> dict[str, Any]:
    """Merge updates into config and persist to disk."""
    current = _read_config_file()
    merged = current.copy()
    merged.update(updates or {})

    # If provider changes and no explicit model is supplied, use provider default model.
    if updates and "provider" in updates and "model" not in updates:
        previous_provider = _validate_provider(str(current.get("provider", "")))
        new_provider = _validate_provider(str(updates.get("provider", "")))
        if new_provider != previous_provider:
            merged["model"] = PROVIDER_DEFAULT_MODELS.get(new_provider, DEFAULT_CONFIG["model"])

    normalized = _normalize_config(merged)
    _write_config_file(normalized)
    return _apply_env_overrides(normalized)


def get_available_models(provider: str | None = None) -> list[str]:
    if provider is None:
        provider = get_config()["provider"]
    provider = _validate_provider(provider)
    return PROVIDER_MODELS.get(provider, [])
