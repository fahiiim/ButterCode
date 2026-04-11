from __future__ import annotations

from collections.abc import AsyncGenerator
from typing import Any

from groq import AsyncGroq

from buttercode.errors import ButterCodeError
from buttercode.models.base import LLMProvider, Message


class GroqProvider(LLMProvider):
    def __init__(self, config: dict[str, Any]) -> None:
        super().__init__(config)
        self.api_key = str(config.get("api_key", "")).strip()
        if not self.api_key:
            raise ButterCodeError(
                code="API_KEY_INVALID",
                message="Groq provider requires an API key.",
                suggestion="Set your Groq key using buttercode config.",
                status_code=401,
            )
        self.model = self.model or "llama-3.3-70b-versatile"
        self.client = AsyncGroq(api_key=self.api_key)

    @staticmethod
    def _map_exception(exc: Exception) -> ButterCodeError:
        status_code = getattr(exc, "status_code", None)
        if status_code == 401:
            return ButterCodeError(
                code="API_KEY_INVALID",
                message="Groq rejected your API key.",
                suggestion="Update your Groq key and retry.",
                status_code=401,
            )
        if status_code == 429:
            return ButterCodeError(
                code="RATE_LIMITED",
                message="Groq rate limit reached.",
                suggestion="Wait briefly or switch provider.",
                status_code=429,
            )
        if status_code == 404:
            return ButterCodeError(
                code="MODEL_NOT_FOUND",
                message="The configured Groq model was not found.",
                suggestion="Pick a valid Groq model.",
                status_code=404,
            )
        return ButterCodeError(
            code="UNKNOWN",
            message=f"Groq request failed: {exc}",
            suggestion="Check provider status and retry.",
            status_code=500,
        )

    async def chat(
        self,
        messages: list[Message],
        temperature: float,
        max_tokens: int,
        stream: bool = False,
    ) -> str | AsyncGenerator[str, None]:
        if stream:
            return self.stream_chat(messages, temperature, max_tokens)

        try:
            response = await self.client.chat.completions.create(
                model=self.model,
                messages=messages,
                temperature=temperature,
                max_tokens=max_tokens,
                stream=False,
            )
            return response.choices[0].message.content or ""
        except Exception as exc:  # pragma: no cover - provider SDK exception mapping
            raise self._map_exception(exc) from exc

    async def stream_chat(
        self,
        messages: list[Message],
        temperature: float,
        max_tokens: int,
    ) -> AsyncGenerator[str, None]:
        try:
            stream = await self.client.chat.completions.create(
                model=self.model,
                messages=messages,
                temperature=temperature,
                max_tokens=max_tokens,
                stream=True,
            )
            async for chunk in stream:
                delta = ""
                if chunk.choices:
                    delta = chunk.choices[0].delta.content or ""
                if delta:
                    yield delta
        except Exception as exc:  # pragma: no cover - provider SDK exception mapping
            raise self._map_exception(exc) from exc

    async def complete(self, prompt: str, max_tokens: int, temperature: float) -> str:
        result = await self.chat(
            messages=[{"role": "user", "content": prompt}],
            temperature=temperature,
            max_tokens=max_tokens,
            stream=False,
        )
        return str(result).strip()
