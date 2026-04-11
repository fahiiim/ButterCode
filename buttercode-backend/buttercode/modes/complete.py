from __future__ import annotations

import asyncio

from buttercode.errors import ButterCodeError
from buttercode.models.router import get_provider
from buttercode.prompts.complete_prompt import COMPLETE_SYSTEM_PROMPT, build_complete_prompt
from buttercode.schemas import CompleteRequest


async def generate_completion(request: CompleteRequest) -> dict[str, object]:
    provider = get_provider()
    prompt = build_complete_prompt(
        language=request.language,
        prefix=request.prefix,
        suffix=request.suffix,
    )

    full_prompt = f"{COMPLETE_SYSTEM_PROMPT}\n\n{prompt}"

    try:
        completion = await asyncio.wait_for(
            provider.complete(
                prompt=full_prompt,
                max_tokens=128,
                temperature=0.15,
            ),
            timeout=3.0,
        )
    except asyncio.TimeoutError:
        return {"completion": "", "is_empty": True}
    except ButterCodeError:
        raise
    except Exception as exc:
        raise ButterCodeError(
            code="UNKNOWN",
            message=f"Inline completion failed: {exc}",
            suggestion="Try again or switch provider.",
            status_code=500,
        ) from exc

    completion = completion or ""
    return {
        "completion": completion,
        "is_empty": not bool(completion.strip()),
    }
