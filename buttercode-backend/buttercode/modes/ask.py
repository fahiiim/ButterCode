from __future__ import annotations

from collections.abc import AsyncGenerator

from buttercode.config import get_config
from buttercode.errors import ButterCodeError
from buttercode.models.router import get_provider
from buttercode.prompts.ask_prompt import build_ask_user_prompt
from buttercode.prompts.domain_detector import detect_domain, get_system_prompt
from buttercode.schemas import AskRequest
from buttercode.utils.sse import sse_event


async def ask_stream(request: AskRequest) -> AsyncGenerator[str, None]:
    config = get_config()
    domain = detect_domain(
        file_path=request.file_path,
        file_content=request.file_content,
        user_message=request.message,
        selected_text=request.selected_text,
    )

    system_prompt = get_system_prompt(domain)
    user_prompt = build_ask_user_prompt(
        message=request.message,
        file_path=request.file_path,
        file_content=request.file_content,
        selected_text=request.selected_text,
        cursor_line=request.cursor_line,
    )

    messages = [
        {"role": "system", "content": system_prompt},
        {"role": "user", "content": user_prompt},
    ]

    try:
        provider = get_provider()
        stream = await provider.stream_chat(
            messages=messages,
            temperature=float(config.get("temperature", 0.7)),
            max_tokens=int(config.get("max_tokens", 2048)),
        )

        async for chunk in stream:
            yield sse_event({"type": "chunk", "content": chunk})

        yield sse_event({"type": "done", "content": ""})
    except ButterCodeError as err:
        yield sse_event({"type": "error", "code": err.code, "message": err.message})
    except Exception as exc:
        yield sse_event(
            {
                "type": "error",
                "code": "UNKNOWN",
                "message": f"Unexpected error in ask mode: {exc}",
            }
        )
