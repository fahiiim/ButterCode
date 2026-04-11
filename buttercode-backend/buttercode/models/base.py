from __future__ import annotations

from abc import ABC, abstractmethod
from collections.abc import AsyncGenerator
from typing import Any


Message = dict[str, str]


class LLMProvider(ABC):
    """Abstract provider contract used by all ButterCode modes."""

    def __init__(self, config: dict[str, Any]) -> None:
        self.config = config
        self.model = str(config.get("model", ""))

    @abstractmethod
    async def chat(
        self,
        messages: list[Message],
        temperature: float,
        max_tokens: int,
        stream: bool = False,
    ) -> str | AsyncGenerator[str, None]:
        """Send a chat-completions request."""

    @abstractmethod
    async def stream_chat(
        self,
        messages: list[Message],
        temperature: float,
        max_tokens: int,
    ) -> AsyncGenerator[str, None]:
        """Stream chat chunks as plain strings."""

    @abstractmethod
    async def complete(
        self,
        prompt: str,
        max_tokens: int,
        temperature: float,
    ) -> str:
        """Return a short completion string for inline suggestions."""
