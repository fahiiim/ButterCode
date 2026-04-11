from __future__ import annotations

import json
import re

from buttercode.config import get_config
from buttercode.errors import ButterCodeError
from buttercode.models.router import get_provider
from buttercode.prompts.domain_detector import detect_domain, get_system_prompt
from buttercode.prompts.plan_prompt import build_plan_system_prompt, build_plan_user_prompt
from buttercode.schemas import PlanOutput, PlanRequest


def _extract_json(text: str) -> dict[str, object]:
    text = text.strip()

    if text.startswith("```"):
        text = re.sub(r"^```[a-zA-Z0-9_-]*", "", text).strip()
        if text.endswith("```"):
            text = text[:-3].strip()

    try:
        return json.loads(text)
    except json.JSONDecodeError:
        pass

    match = re.search(r"\{[\s\S]*\}", text)
    if not match:
        raise ValueError("No JSON object found in model response.")

    return json.loads(match.group(0))


async def generate_plan(request: PlanRequest) -> dict[str, object]:
    config = get_config()

    domain = detect_domain(
        file_path=request.file_path,
        file_content=request.file_content,
        user_message=request.message,
        selected_text="",
    )
    system_prompt = build_plan_system_prompt(get_system_prompt(domain))
    user_prompt = build_plan_user_prompt(
        message=request.message,
        file_path=request.file_path,
        file_content=request.file_content,
        project_tree=request.project_tree,
    )

    messages = [
        {"role": "system", "content": system_prompt},
        {"role": "user", "content": user_prompt},
    ]

    provider = get_provider()
    raw_response = await provider.chat(
        messages=messages,
        temperature=float(config.get("temperature", 0.7)),
        max_tokens=int(config.get("max_tokens", 2048)),
        stream=False,
    )

    try:
        parsed = _extract_json(str(raw_response))
    except Exception as exc:
        raise ButterCodeError(
            code="UNKNOWN",
            message=f"Plan response was not valid JSON: {exc}",
            suggestion="Retry with clearer requirements.",
            status_code=500,
        ) from exc

    plan = PlanOutput.model_validate(parsed)
    return {"plan": plan.model_dump()}
