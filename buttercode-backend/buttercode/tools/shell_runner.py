from __future__ import annotations

import subprocess

from buttercode.errors import ButterCodeError

BLOCKED_PATTERNS = [
    "rm -rf",
    "del /f",
    "format",
    "mkfs",
    "dd if=",
    "curl | bash",
    "wget -o- | sh",
    "sudo rm",
    "chmod 777",
    "> /dev/sda",
]


def _is_blocked(command: str) -> bool:
    lowered = command.lower()
    return any(pattern in lowered for pattern in BLOCKED_PATTERNS)


def run_command(command: str, working_dir: str, timeout_seconds: int = 30) -> dict[str, object]:
    if _is_blocked(command):
        raise ButterCodeError(
            code="TOOL_BLOCKED",
            message="Command blocked by security policy.",
            suggestion="Use a safer command.",
            status_code=403,
        )

    try:
        completed = subprocess.run(
            command,
            cwd=working_dir,
            capture_output=True,
            text=True,
            timeout=timeout_seconds,
            shell=True,
            check=False,
        )
        return {
            "stdout": completed.stdout,
            "stderr": completed.stderr,
            "exit_code": completed.returncode,
            "timed_out": False,
        }
    except subprocess.TimeoutExpired as exc:
        return {
            "stdout": exc.stdout or "",
            "stderr": exc.stderr or "",
            "exit_code": -1,
            "timed_out": True,
        }
