from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field


class AskRequest(BaseModel):
    message: str
    file_path: str = ""
    file_content: str = ""
    selected_text: str = ""
    cursor_line: int | None = None


class PlanRequest(BaseModel):
    message: str
    file_path: str = ""
    file_content: str = ""
    project_tree: str = ""


class AgentRequest(BaseModel):
    message: str
    working_directory: str
    file_path: str = ""
    file_content: str = ""


class CompleteRequest(BaseModel):
    file_path: str = ""
    prefix: str = ""
    suffix: str = ""
    cursor_line: int = 1
    cursor_column: int = 1
    language: str = "text"


class ConfigUpdateRequest(BaseModel):
    provider: str | None = None
    model: str | None = None
    api_key: str | None = None
    temperature: float | None = None
    max_tokens: int | None = None
    stream: bool | None = None
    thinking_mode: bool | None = None
    server_port: int | None = None
    server_host: str | None = None
    fallback_providers: list[str] | None = None


class ConfigTestRequest(BaseModel):
    provider: str | None = None
    model: str | None = None
    api_key: str | None = None


class PlanStep(BaseModel):
    step_number: int
    title: str
    description: str
    files_to_create: list[str] = Field(default_factory=list)
    files_to_modify: list[str] = Field(default_factory=list)
    code_hint: str = ""


class PlanOutput(BaseModel):
    summary: str
    steps: list[PlanStep]
    estimated_complexity: Literal["low", "medium", "high"]
    warnings: list[str] = Field(default_factory=list)


class CompletionResponse(BaseModel):
    completion: str
    is_empty: bool
