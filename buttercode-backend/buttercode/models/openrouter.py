from __future__ import annotations

import json
from collections.abc import AsyncGenerator
from typing import Any

import httpx

from buttercode.errors import ButterCodeError, map_status_to_error
from buttercode.models.base import LLMProvider, Message


class OpenRouterProvider(LLMProvider):
    BASE_URL = "https://openrouter.ai/api/v1"

    def __init__(self, config: dict[str, Any]) -> None:
        super().__init__(config)
        self.api_key = str(config.get("api_key", "")).strip()
        if not self.api_key:
            raise ButterCodeError(
                code="API_KEY_INVALID",
                message="OpenRouter provider requires an API key.",
                suggestion="Set your OpenRouter key using buttercode config.",
                status_code=401,
            )

    def _headers(self) -> dict[str, str]:
        return {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
            "HTTP-Referer": "https://buttercode.dev",
            "X-Title": "ButterCode",
        }

    def _payload(
        self,
        messages: list[Message],
        temperature: float,
        max_tokens: int,
        stream: bool,
    ) -> dict[str, Any]:
        return {
            "model": self.model,
            "messages": messages,
            "temperature": temperature,
            "max_tokens": max_tokens,
            "stream": stream,
        }

    async def chat(
        self,
        messages: list[Message],
        temperature: float,
        max_tokens: int,
        stream: bool = False,
    ) -> str | AsyncGenerator[str, None]:
        if stream:
            return self.stream_chat(messages, temperature, max_tokens)

        async with httpx.AsyncClient(base_url=self.BASE_URL, timeout=60.0) as client:
            response = await client.post(
                "/chat/completions",
                headers=self._headers(),
                json=self._payload(messages, temperature, max_tokens, stream=False),
            )

        if response.status_code >= 400:
            raise map_status_to_error(response.status_code, response.text)

        data = response.json()
        return str(data.get("choices", [{}])[0].get("message", {}).get("content", ""))

    async def stream_chat(
        self,
        messages: list[Message],
        temperature: float,
        max_tokens: int,
    ) -> AsyncGenerator[str, None]:
        async with httpx.AsyncClient(base_url=self.BASE_URL, timeout=90.0) as client:
            async with client.stream(
                "POST",
                "/chat/completions",
                headers=self._headers(),
                json=self._payload(messages, temperature, max_tokens, stream=True),
            ) as response:
                if response.status_code >= 400:
                    text = await response.aread()
                    raise map_status_to_error(response.status_code, text.decode("utf-8", errors="ignore"))

                async for line in response.aiter_lines():
                    if not line or not line.startswith("data:"):
                        continue
                    payload = line.removeprefix("data:").strip()
                    if payload == "[DONE]":
                        break
                    try:
                        chunk = json.loads(payload)
                    except json.JSONDecodeError:
                        continue
                    delta = (
                        chunk.get("choices", [{}])[0]
                        .get("delta", {})
                        .get("content", "")
                    )
                    if delta:
                        yield str(delta)

    async def complete(self, prompt: str, max_tokens: int, temperature: float) -> str:
        result = await self.chat(
            messages=[{"role": "user", "content": prompt}],
            temperature=temperature,
            max_tokens=max_tokens,
            stream=False,
        )
        return str(result).strip()
