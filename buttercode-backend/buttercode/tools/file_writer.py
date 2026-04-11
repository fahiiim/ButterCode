from __future__ import annotations

import difflib
import tempfile
from pathlib import Path

from buttercode.errors import ButterCodeError


def _resolve_safe_path(path: str, working_dir: str) -> Path:
    base = Path(working_dir).resolve()
    target = (base / path).resolve() if not Path(path).is_absolute() else Path(path).resolve()

    if base != target and base not in target.parents:
        raise ButterCodeError(
            code="FILE_OUTSIDE_DIR",
            message="Attempted to write file outside the working directory.",
            suggestion="Only write files under the current project.",
            status_code=403,
        )

    return target


def _backup_file(path: Path) -> None:
    if not path.exists():
        return

    backup_root = Path(tempfile.gettempdir()) / "buttercode_backups"
    backup_root.mkdir(parents=True, exist_ok=True)

    safe_name = str(path).replace(":", "_").replace("\\", "_").replace("/", "_")
    backup_path = backup_root / f"{safe_name}.bak"
    backup_path.write_text(path.read_text(encoding="utf-8", errors="ignore"), encoding="utf-8")


def write_file(path: str, content: str, working_dir: str) -> dict[str, object]:
    target = _resolve_safe_path(path, working_dir)
    target.parent.mkdir(parents=True, exist_ok=True)

    old_text = ""
    if target.exists():
        old_text = target.read_text(encoding="utf-8", errors="ignore")
        _backup_file(target)

    old_lines = old_text.splitlines(keepends=True)
    new_lines = content.splitlines(keepends=True)

    diff_lines = list(
        difflib.unified_diff(
            old_lines,
            new_lines,
            fromfile=f"a/{target}",
            tofile=f"b/{target}",
            lineterm="",
        )
    )
    diff_text = "\n".join(diff_lines)

    lines_added = sum(1 for line in diff_lines if line.startswith("+") and not line.startswith("+++"))
    lines_removed = sum(1 for line in diff_lines if line.startswith("-") and not line.startswith("---"))

    target.write_text(content, encoding="utf-8")

    return {
        "path": str(target),
        "diff": diff_text,
        "lines_added": lines_added,
        "lines_removed": lines_removed,
        "success": True,
    }
