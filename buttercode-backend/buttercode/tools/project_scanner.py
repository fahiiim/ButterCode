from __future__ import annotations

from pathlib import Path

SKIP_DIRS = {"node_modules", ".git", "__pycache__", ".venv", "dist", "build", ".next", "target"}
SKIP_SUFFIXES = {".pyc", ".o", ".so", ".class"}
ENTRYPOINT_CANDIDATES = {"main.py", "app.py", "server.py", "index.js", "main.go"}


def _should_skip(path: Path) -> bool:
    if path.name in SKIP_DIRS:
        return True
    return path.suffix in SKIP_SUFFIXES


def _format_tree(root: Path, max_depth: int = 3) -> tuple[str, list[Path]]:
    lines: list[str] = [root.name]
    collected_files: list[Path] = []

    def walk(directory: Path, depth: int) -> None:
        if depth > max_depth:
            return

        entries = sorted(directory.iterdir(), key=lambda p: (p.is_file(), p.name.lower()))
        for entry in entries:
            if _should_skip(entry):
                continue

            indent = "  " * depth
            lines.append(f"{indent}- {entry.name}{'/' if entry.is_dir() else ''}")

            if entry.is_file():
                collected_files.append(entry)
            elif entry.is_dir():
                walk(entry, depth + 1)

    walk(root, 1)
    return "\n".join(lines), collected_files


def _detect_stack(files: list[Path], root: Path) -> list[str]:
    names = {f.name for f in files}
    rels = {str(f.relative_to(root)).replace("\\", "/") for f in files}

    stack: list[str] = []
    if "package.json" in names:
        stack.append("nodejs")
    if "requirements.txt" in names or "pyproject.toml" in names:
        stack.append("python")
    if "go.mod" in names:
        stack.append("go")
    if "Cargo.toml" in names:
        stack.append("rust")
    if "pom.xml" in names:
        stack.append("java")
    if "Dockerfile" in names:
        stack.append("docker")
    if "docker-compose.yml" in names or "docker-compose.yaml" in names:
        stack.append("docker-compose")
    if any(rel.startswith(".github/workflows/") for rel in rels):
        stack.append("github-actions")

    return stack


def scan_project(directory: str) -> dict[str, object]:
    root = Path(directory).resolve()
    if not root.exists() or not root.is_dir():
        return {
            "tree": "",
            "tech_stack": [],
            "entry_points": [],
            "total_files": 0,
        }

    tree, files = _format_tree(root, max_depth=3)
    tech_stack = _detect_stack(files, root)
    entry_points = [str(f.relative_to(root)).replace("\\", "/") for f in files if f.name in ENTRYPOINT_CANDIDATES]

    return {
        "tree": tree,
        "tech_stack": tech_stack,
        "entry_points": entry_points,
        "total_files": len(files),
    }
