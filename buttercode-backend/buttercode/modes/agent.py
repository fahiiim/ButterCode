from __future__ import annotations

import json
from collections.abc import AsyncGenerator
from pathlib import Path
from typing import Any

from buttercode.config import get_config
from buttercode.errors import ButterCodeError
from buttercode.models.router import get_provider
from buttercode.prompts.agent_prompt import build_agent_system_prompt
from buttercode.prompts.domain_detector import detect_domain, get_system_prompt
from buttercode.schemas import AgentRequest
from buttercode.tools.file_reader import read_file
from buttercode.tools.file_writer import write_file
from buttercode.tools.project_scanner import scan_project
from buttercode.tools.shell_runner import run_command
from buttercode.utils.context import truncate_text
from buttercode.utils.sse import sse_event


def _search_in_files(query: str, directory: str, max_results: int = 25) -> str:
    root = Path(directory).resolve()
    if not root.exists() or not root.is_dir():
        return "directory not found"

    results: list[str] = []
    lowered_query = query.lower()

    for path in root.rglob("*"):
        if not path.is_file():
            continue
        if any(part in {".git", "node_modules", ".venv", "__pycache__"} for part in path.parts):
            continue
        try:
            text = path.read_text(encoding="utf-8", errors="ignore")
        except OSError:
            continue

        for idx, line in enumerate(text.splitlines(), start=1):
            if lowered_query in line.lower():
                rel = str(path.relative_to(root)).replace("\\", "/")
                results.append(f"{rel}:{idx}: {line.strip()}")
                if len(results) >= max_results:
                    return "\n".join(results)

    return "\n".join(results) if results else "no matches found"


def _parse_agent_decision(text: str) -> dict[str, Any]:
    cleaned = text.strip()
    if cleaned.startswith("```"):
        cleaned = cleaned.strip("`")
        cleaned = cleaned.replace("json", "", 1).strip()

    try:
        return json.loads(cleaned)
    except json.JSONDecodeError:
        start = cleaned.find("{")
        end = cleaned.rfind("}")
        if start != -1 and end != -1 and end > start:
            return json.loads(cleaned[start : end + 1])
        return {"thought": cleaned, "action": "final", "final_answer": cleaned}


async def agent_stream(request: AgentRequest) -> AsyncGenerator[str, None]:
    config = get_config()
    provider = get_provider()

    domain = detect_domain(
        file_path=request.file_path,
        file_content=request.file_content,
        user_message=request.message,
        selected_text="",
    )

    system_prompt = build_agent_system_prompt(get_system_prompt(domain))
    working_dir = str(Path(request.working_directory).resolve())

    yield sse_event({"type": "thought", "content": "I need to scan the project first."})
    yield sse_event({"type": "tool_call", "tool": "list_directory", "input": working_dir})

    scan = scan_project(working_dir)
    initial_tree = truncate_text(str(scan.get("tree", "")), 3500, from_start=True)
    yield sse_event({"type": "tool_result", "content": initial_tree})

    transcript = (
        "You are in an iterative tool-using loop. "
        "Return JSON only with keys: thought, action, input, final_answer. "
        "Valid actions: read_file, write_file, list_directory, run_command, search_in_files, final.\n\n"
        f"Task: {request.message}\n"
        f"Working directory: {working_dir}\n"
        f"Initial project tree:\n{initial_tree}\n"
    )

    for _step in range(1, 9):
        messages = [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": transcript},
        ]

        raw = await provider.chat(
            messages=messages,
            temperature=float(config.get("temperature", 0.7)),
            max_tokens=int(config.get("max_tokens", 2048)),
            stream=False,
        )
        decision = _parse_agent_decision(str(raw))

        thought = str(decision.get("thought", "Thinking through next step.")).strip()
        action = str(decision.get("action", "final")).strip()
        action_input = decision.get("input", "")

        yield sse_event({"type": "thought", "content": thought})

        if action == "final":
            summary = str(decision.get("final_answer", thought))
            yield sse_event({"type": "done", "summary": summary})
            return

        try:
            if action == "list_directory":
                dir_to_scan = str(action_input or working_dir)
                yield sse_event({"type": "tool_call", "tool": "list_directory", "input": dir_to_scan})
                result = scan_project(dir_to_scan).get("tree", "")
                result_text = truncate_text(str(result), 3500, from_start=True)
                yield sse_event({"type": "tool_result", "content": result_text})

            elif action == "read_file":
                target = str(action_input)
                yield sse_event({"type": "tool_call", "tool": "read_file", "input": target})
                result_text = read_file(target, working_dir)
                result_text = truncate_text(result_text, 5000, from_start=True)
                yield sse_event({"type": "tool_result", "content": result_text})

            elif action == "write_file":
                payload = action_input
                if isinstance(payload, str):
                    payload = json.loads(payload)
                path = str(payload.get("path", ""))
                content = str(payload.get("content", ""))

                yield sse_event({"type": "writing_file", "path": str(Path(working_dir, path))})
                write_result = write_file(path=path, content=content, working_dir=working_dir)
                diff_text = truncate_text(str(write_result.get("diff", "")), 7000, from_start=True)
                yield sse_event({"type": "diff", "content": diff_text})
                result_text = json.dumps(write_result)
                yield sse_event({"type": "tool_result", "content": result_text})

            elif action == "run_command":
                command = str(action_input)
                yield sse_event({"type": "tool_call", "tool": "run_command", "input": command})
                run_result = run_command(command=command, working_dir=working_dir)
                result_text = truncate_text(json.dumps(run_result), 5000, from_start=True)
                yield sse_event({"type": "tool_result", "content": result_text})

            elif action == "search_in_files":
                payload = action_input
                if isinstance(payload, str):
                    try:
                        payload = json.loads(payload)
                    except json.JSONDecodeError:
                        payload = {"query": action_input, "directory": working_dir}
                query = str(payload.get("query", ""))
                directory = str(payload.get("directory", working_dir))

                yield sse_event(
                    {
                        "type": "tool_call",
                        "tool": "search_in_files",
                        "input": {"query": query, "directory": directory},
                    }
                )
                result_text = _search_in_files(query=query, directory=directory)
                yield sse_event({"type": "tool_result", "content": truncate_text(result_text, 5000, True)})
            else:
                result_text = f"Unknown action '{action}'. Use one of the supported tools or final."
                yield sse_event({"type": "tool_result", "content": result_text})

            transcript += (
                f"\nTHOUGHT: {thought}\n"
                f"ACTION: {action}\n"
                f"INPUT: {action_input}\n"
                f"OBSERVATION: {result_text}\n"
            )
        except ButterCodeError as err:
            yield sse_event({"type": "error", "code": err.code, "message": err.message})
            yield sse_event({"type": "done", "summary": "Task stopped due to a policy or security error."})
            return
        except Exception as exc:
            yield sse_event({"type": "error", "code": "UNKNOWN", "message": str(exc)})
            yield sse_event({"type": "done", "summary": "Task stopped due to unexpected error."})
            return

    yield sse_event({"type": "done", "summary": "Reached step limit; please refine task for continued execution."})
