from __future__ import annotations


def count_tokens(text: str) -> int:
    """Approximate token count using 4 chars per token."""
    if not text:
        return 0
    return max(1, len(text) // 4)


def truncate_text(text: str, max_chars: int, from_start: bool = True) -> str:
    if len(text) <= max_chars:
        return text
    return text[:max_chars] if from_start else text[-max_chars:]


def extract_window_around_cursor(file_content: str, cursor_line: int | None, total_chars: int = 3000) -> str:
    if not file_content:
        return ""
    if cursor_line is None or cursor_line <= 0:
        return truncate_text(file_content, total_chars, from_start=True)

    lines = file_content.splitlines(keepends=True)
    line_index = min(max(cursor_line - 1, 0), max(len(lines) - 1, 0))

    cursor_char_offset = sum(len(line) for line in lines[:line_index])
    half = total_chars // 2
    start = max(0, cursor_char_offset - half)
    end = min(len(file_content), cursor_char_offset + half)

    return file_content[start:end]


def trim_for_completion(prefix: str, suffix: str, prefix_chars: int = 500, suffix_chars: int = 200) -> tuple[str, str]:
    return (prefix[-prefix_chars:] if len(prefix) > prefix_chars else prefix, suffix[:suffix_chars])
