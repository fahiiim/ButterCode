from __future__ import annotations

from buttercode.utils.context import trim_for_completion

COMPLETE_SYSTEM_PROMPT = (
    "You are a code completion engine. Return only completion text, no markdown, no explanation. "
    "Complete current line or next 1-5 lines, match style, never repeat prefix code."
)


def build_complete_prompt(language: str, prefix: str, suffix: str) -> str:
    trimmed_prefix, trimmed_suffix = trim_for_completion(prefix, suffix, 500, 200)
    return (
        f"{language} code. Complete after the cursor marker <CURSOR>:\n\n"
        f"{trimmed_prefix}<CURSOR>{trimmed_suffix}"
    )
