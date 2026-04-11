from __future__ import annotations

from pathlib import Path

from buttercode.errors import ButterCodeError


def _resolve_safe_path(path: str, working_dir: str) -> Path:
    base = Path(working_dir).resolve()
    target = (base / path).resolve() if not Path(path).is_absolute() else Path(path).resolve()

    if base != target and base not in target.parents:
        raise ButterCodeError(
            code="FILE_OUTSIDE_DIR",
            message="Attempted to access a file outside the working directory.",
            suggestion="Use a path inside the project directory.",
            status_code=403,
        )
    return target


def read_file(path: str, working_dir: str) -> str:
    target = _resolve_safe_path(path, working_dir)

    if not target.exists() or not target.is_file():
        return f"file not found: {target}"

    raw = target.read_bytes()
    if b"\x00" in raw:
        return "binary file, cannot read"

    decoded = None
    for encoding in ("utf-8", "latin-1"):
        try:
            decoded = raw.decode(encoding)
            break
        except UnicodeDecodeError:
            continue

    if decoded is None:
        return "unable to decode file content"

    if len(decoded) > 5000:
        return decoded[:5000] + "\n\n[file truncated, showing first 5000 chars]"

    return decoded
