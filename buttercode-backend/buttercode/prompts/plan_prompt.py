from __future__ import annotations

from buttercode.utils.context import truncate_text

PLAN_JSON_INSTRUCTION = """When given a feature request, you MUST respond in the following JSON format ONLY. No prose outside the JSON:
{
  \"summary\": \"one sentence describing the overall plan\",
  \"steps\": [
    {
      \"step_number\": 1,
      \"title\": \"short title\",
      \"description\": \"what to do and why\",
      \"files_to_create\": [\"list of new files\"],
      \"files_to_modify\": [\"list of files to change\"],
      \"code_hint\": \"optional small code snippet showing the key change\"
    }
  ],
  \"estimated_complexity\": \"low | medium | high\",
  \"warnings\": [\"any gotchas or things to watch out for\"]
}"""


def build_plan_system_prompt(domain_prompt: str) -> str:
    return f"{domain_prompt}\n\n{PLAN_JSON_INSTRUCTION}"


def build_plan_user_prompt(message: str, file_path: str, file_content: str, project_tree: str) -> str:
    return (
        "Project structure:\n"
        f"{truncate_text(project_tree or '', 1000, from_start=True)}\n\n"
        f"Current file: {file_path}\n"
        "```\n"
        f"{truncate_text(file_content or '', 2000, from_start=True)}\n"
        "```\n\n"
        f"Feature request: {message}\n\n"
        "Respond with a JSON plan only."
    )
