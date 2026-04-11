from __future__ import annotations

from pathlib import Path

from buttercode.utils.context import extract_window_around_cursor, truncate_text


def build_ask_user_prompt(
    message: str,
    file_path: str,
    file_content: str,
    selected_text: str = "",
    cursor_line: int | None = None,
) -> str:
    language = Path(file_path or "").suffix.lstrip(".") or "text"

    if selected_text.strip():
        context_snippet = extract_window_around_cursor(file_content, cursor_line, total_chars=3000)
        return (
            "I have selected this code:\n"
            "```\n"
            f"{selected_text}\n"
            "```\n"
            "In the context of this file:\n"
            "```\n"
            f"{context_snippet}\n"
            "```\n"
            f"My question: {message}"
        )

    file_snippet = truncate_text(file_content, 3000, from_start=True)
    return (
        f"In this {language} file ({file_path}):\n"
        "```\n"
        f"{file_snippet}\n"
        "```\n"
        f"My question: {message}"
    )
