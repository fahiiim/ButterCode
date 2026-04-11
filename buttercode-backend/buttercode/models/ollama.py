from __future__ import annotations

import json
from collections.abc import AsyncGenerator
from typing import Any

import httpx

from buttercode.errors import ButterCodeError, map_status_to_error
from buttercode.models.base import LLMProvider, Message


class OllamaProvider(LLMProvider):
    BASE_URL = "http://localhost:11434"

    def __init__(self, config: dict[str, Any]) -> None:
        super().__init__(config)
        self.model = self.model or "qwen2.5-coder:7b"

    async def _ensure_running(self) -> None:
        try:
            async with httpx.AsyncClient(base_url=self.BASE_URL, timeout=3.0) as client:
                response = await client.get("/")
                if response.status_code >= 500:
                    raise ButterCodeError(
                        code="PROVIDER_OFFLINE",
                        message="Ollama appears to be unavailable.",
                        suggestion="Run `ollama serve` and ensure localhost:11434 is reachable.",
                        status_code=503,
                    )
        except httpx.HTTPError as exc:
            raise ButterCodeError(
                code="PROVIDER_OFFLINE",
                message="Ollama is not running on localhost:11434.",
                suggestion="Install Ollama and start it with `ollama serve`.",
                status_code=503,
            ) from exc

    @staticmethod
    def _payload(messages: list[Message], model: str, stream: bool) -> dict[str, Any]:
        return {
            "model": model,
            "messages": messages,
            "stream": stream,
        }

    async def chat(
        self,
        messages: list[Message],
        temperature: float,
        max_tokens: int,
        stream: bool = False,
    ) -> str | AsyncGenerator[str, None]:
        await self._ensure_running()
        if stream:
            return self.stream_chat(messages, temperature, max_tokens)

        payload = self._payload(messages, self.model, stream=False)
        payload["options"] = {"temperature": temperature, "num_predict": max_tokens}

        async with httpx.AsyncClient(base_url=self.BASE_URL, timeout=60.0) as client:
            response = await client.post("/api/chat", json=payload)

        if response.status_code >= 400:
            raise map_status_to_error(response.status_code, response.text)

        data = response.json()
        return str(data.get("message", {}).get("content", ""))

    async def stream_chat(
        self,
        messages: list[Message],
        temperature: float,
        max_tokens: int,
    ) -> AsyncGenerator[str, None]:
        await self._ensure_running()

        payload = self._payload(messages, self.model, stream=True)
        payload["options"] = {"temperature": temperature, "num_predict": max_tokens}

        async with httpx.AsyncClient(base_url=self.BASE_URL, timeout=90.0) as client:
            async with client.stream("POST", "/api/chat", json=payload) as response:
                if response.status_code >= 400:
                    text = await response.aread()
                    raise map_status_to_error(response.status_code, text.decode("utf-8", errors="ignore"))

                async for line in response.aiter_lines():
                    if not line:
                        continue
                    try:
                        chunk = json.loads(line)
                    except json.JSONDecodeError:
                        continue
                    delta = chunk.get("message", {}).get("content", "")
                    if delta:
                        yield str(delta)
                    if chunk.get("done") is True:
                        break

    async def complete(self, prompt: str, max_tokens: int, temperature: float) -> str:
        await self._ensure_running()
        payload = {
            "model": self.model,
            "prompt": prompt,
            "stream": False,
            "options": {"temperature": temperature, "num_predict": max_tokens},
        }

        async with httpx.AsyncClient(base_url=self.BASE_URL, timeout=20.0) as client:
            response = await client.post("/api/generate", json=payload)

        if response.status_code >= 400:
            raise map_status_to_error(response.status_code, response.text)

        data = response.json()
        return str(data.get("response", "")).strip()
