from __future__ import annotations

import asyncio
import json
import os
import time
from pathlib import Path

import click
import httpx
import psutil
import uvicorn
from rich.console import Console
from rich.table import Table

from buttercode.config import (
    CONFIG_DIR,
    PROVIDER_DEFAULT_MODELS,
    SUPPORTED_PROVIDERS,
    get_available_models,
    get_config,
    save_config,
)
from buttercode.errors import ButterCodeError
from buttercode.models.router import reset_provider_cache, test_provider_connection

console = Console()
PID_FILE = CONFIG_DIR / "server.pid"


def _write_pid(pid: int) -> None:
    CONFIG_DIR.mkdir(parents=True, exist_ok=True)
    PID_FILE.write_text(str(pid), encoding="utf-8")


def _read_pid() -> int | None:
    if not PID_FILE.exists():
        return None
    try:
        return int(PID_FILE.read_text(encoding="utf-8").strip())
    except ValueError:
        return None


def _remove_pid() -> None:
    if PID_FILE.exists():
        PID_FILE.unlink(missing_ok=True)


def _is_running(pid: int) -> bool:
    return psutil.pid_exists(pid)


def _normalize_interactive_model_input(raw_model: str, default_model: str) -> tuple[str, bool]:
    candidate = (raw_model or "").strip()
    if not candidate:
        return default_model, True
    if candidate.lower() in {"y", "yes"}:
        return default_model, True
    return candidate, False


def _test_config_now(override: dict[str, object] | None = None) -> tuple[bool, str]:
    try:
        result = asyncio.run(test_provider_connection(config_override=override))
        return True, f"OK ({result.get('provider')}/{result.get('model')})"
    except ButterCodeError as exc:
        return False, f"{exc.code}: {exc.message} | Suggestion: {exc.suggestion}"
    except Exception as exc:
        details = str(exc).strip()
        return False, details or exc.__class__.__name__


@click.group(help="ButterCode backend CLI")
def main() -> None:
    pass


@main.command("start")
@click.option("--port", type=int, default=None, help="Server port")
@click.option("--host", type=str, default=None, help="Server host")
def start_command(port: int | None, host: str | None) -> None:
    cfg = get_config()
    host = host or str(cfg.get("server_host", "127.0.0.1"))
    port = port or int(cfg.get("server_port", 8765))

    console.print(f"ButterCode is running on localhost:{port}")
    console.print(f"Provider: {cfg.get('provider')}  Model: {cfg.get('model')}")

    _write_pid(os.getpid())
    try:
        uvicorn.run("buttercode.main:app", host=host, port=port, log_level="info")
    finally:
        _remove_pid()


@main.command("stop")
def stop_command() -> None:
    pid = _read_pid()
    if not pid:
        console.print("No ButterCode server PID file found.")
        return

    if not _is_running(pid):
        console.print(f"Stale PID file found for PID {pid}; removing it.")
        _remove_pid()
        return

    process = psutil.Process(pid)
    process.terminate()
    try:
        process.wait(timeout=5)
    except psutil.TimeoutExpired:
        process.kill()

    _remove_pid()
    console.print(f"Stopped ButterCode server (PID {pid}).")


@main.group("config", invoke_without_command=True)
@click.pass_context
def config_group(ctx: click.Context) -> None:
    if ctx.invoked_subcommand:
        return

    cfg = get_config()
    table = Table(title="Current ButterCode Config")
    table.add_column("Key")
    table.add_column("Value")

    for key, value in cfg.items():
        display = "***" if key == "api_key" and value else str(value)
        table.add_row(key, display)

    console.print(table)

    if not click.confirm("Update configuration interactively?", default=True):
        return

    provider = click.prompt(
        "Provider",
        type=click.Choice(sorted(SUPPORTED_PROVIDERS), case_sensitive=False),
        default=str(cfg.get("provider", "zai")),
    )
    provider = provider.lower()

    model_default = PROVIDER_DEFAULT_MODELS.get(provider, str(cfg.get("model", "")))
    model_input = click.prompt("Model", default=model_default)
    model, corrected = _normalize_interactive_model_input(model_input, model_default)
    if corrected and model_input.strip().lower() in {"y", "yes"}:
        console.print(f"Interpreted model input '{model_input}' as confirmation; using default model: {model_default}")

    api_key = ""
    if provider != "ollama":
        api_key = click.prompt("API Key", default=str(cfg.get("api_key", "")), hide_input=True)

    updates: dict[str, object] = {
        "provider": provider,
        "model": model,
    }
    if provider != "ollama":
        updates["api_key"] = api_key

    updated = save_config(updates)
    reset_provider_cache()

    ok, msg = _test_config_now({
        "provider": updated.get("provider"),
        "model": updated.get("model"),
        "api_key": updated.get("api_key"),
    })
    if ok:
        console.print(f"Config saved and test passed: {msg}")
    else:
        console.print(f"Config saved but test failed: {msg}")


@config_group.command("set")
@click.option("--provider", type=click.Choice(sorted(SUPPORTED_PROVIDERS), case_sensitive=False), default=None)
@click.option("--model", type=str, default=None)
@click.option("--api-key", type=str, default=None)
@click.option("--temperature", type=float, default=None)
@click.option("--max-tokens", type=int, default=None)
def config_set_command(
    provider: str | None,
    model: str | None,
    api_key: str | None,
    temperature: float | None,
    max_tokens: int | None,
) -> None:
    updates: dict[str, object] = {}
    if provider is not None:
        normalized_provider = provider.lower()
        updates["provider"] = normalized_provider
        if model is None:
            updates["model"] = PROVIDER_DEFAULT_MODELS.get(normalized_provider, "")
    if model is not None:
        updates["model"] = model
    if api_key is not None:
        updates["api_key"] = api_key
    if temperature is not None:
        updates["temperature"] = temperature
    if max_tokens is not None:
        updates["max_tokens"] = max_tokens

    if not updates:
        console.print("No values were provided.")
        return

    updated = save_config(updates)
    reset_provider_cache()

    ok, msg = _test_config_now({
        "provider": updated.get("provider"),
        "model": updated.get("model"),
        "api_key": updated.get("api_key"),
    })
    if ok:
        console.print(f"Config updated and test passed: {msg}")
    else:
        console.print(f"Config updated but test failed: {msg}")


@main.command("status")
def status_command() -> None:
    cfg = get_config()
    pid = _read_pid()

    running = False
    uptime_seconds = 0.0
    if pid and _is_running(pid):
        running = True
        proc = psutil.Process(pid)
        uptime_seconds = max(0.0, time.time() - proc.create_time())

    latency_ms = None
    health_payload: dict[str, object] = {}
    host = cfg.get("server_host", "127.0.0.1")
    port = cfg.get("server_port", 8765)
    url = f"http://{host}:{port}/health"

    try:
        start = time.perf_counter()
        response = httpx.get(url, timeout=3.0)
        latency_ms = (time.perf_counter() - start) * 1000
        if response.status_code == 200:
            health_payload = response.json()
    except Exception:
        pass

    table = Table(title="ButterCode Status")
    table.add_column("Field")
    table.add_column("Value")
    table.add_row("Running", str(running))
    table.add_row("PID", str(pid or "-"))
    table.add_row("Provider", str(cfg.get("provider")))
    table.add_row("Model", str(cfg.get("model")))
    table.add_row("Uptime (s)", f"{uptime_seconds:.1f}" if running else "-")
    table.add_row("Latency (ms)", f"{latency_ms:.1f}" if latency_ms is not None else "-")
    table.add_row("Health", json.dumps(health_payload) if health_payload else "unavailable")
    console.print(table)


@main.command("models")
def models_command() -> None:
    cfg = get_config()
    provider = str(cfg.get("provider", "zai"))
    selected = str(cfg.get("model", ""))

    models = get_available_models(provider)
    if not models:
        console.print(f"No curated models found for provider: {provider}")
        return

    table = Table(title=f"Models for provider: {provider}")
    table.add_column("Selected")
    table.add_column("Model")

    for model in models:
        marker = "*" if model == selected else ""
        table.add_row(marker, model)

    console.print(table)


if __name__ == "__main__":
    main()
