from __future__ import annotations

from pathlib import Path

from buttercode.prompts.system_prompts import get_system_prompt

DOMAINS = {
    "ai_ml",
    "frontend",
    "backend",
    "data_science",
    "devops",
    "mlops",
    "llmops",
    "computer_engineering",
}

DOMAIN_KEYWORDS: dict[str, set[str]] = {
    "ai_ml": {
        "torch",
        "tensorflow",
        "keras",
        "sklearn",
        "nn.module",
        "optimizer",
        "epoch",
        "dataloader",
        "accuracy",
        "loss",
        "model.fit",
        "transformers",
        "automodel",
        "gradient",
    },
    "frontend": {
        "react",
        "usestate",
        "useeffect",
        "component",
        "props",
        "classname",
        "tailwind",
        "next/",
        "vite",
        "webpack",
        "dom",
    },
    "backend": {
        "fastapi",
        "django",
        "flask",
        "express",
        "router",
        "@app.route",
        "@router",
        "jwt",
        "oauth",
        "sqlalchemy",
        "mongoose",
        "prisma",
        "rest",
        "graphql",
        "middleware",
    },
    "data_science": {
        "pandas",
        "numpy",
        "matplotlib",
        "seaborn",
        "plotly",
        "dataframe",
        "groupby",
        "pd.read",
        "describe",
        "corr",
        "scipy",
        "statsmodels",
        "hypothesis",
        "eda",
    },
    "devops": {
        "docker",
        "dockerfile",
        "kubernetes",
        "kubectl",
        "helm",
        "terraform",
        "ansible",
        "github actions",
        "ci/cd",
        "container",
        "pod",
        "ingress",
        "service",
        "deployment",
    },
    "mlops": {
        "mlflow",
        "dvc",
        "wandb",
        "weights_and_biases",
        "airflow",
        "kubeflow",
        "model registry",
        "artifact",
        "feature store",
        "drift",
        "retraining",
        "bentoml",
        "seldon",
        "triton",
        "pipeline",
        "experiment",
    },
    "llmops": {
        "langchain",
        "llamaindex",
        "rag",
        "vector",
        "embedding",
        "chroma",
        "pinecone",
        "weaviate",
        "lora",
        "qlora",
        "gguf",
        "llm",
        "prompt",
        "agent",
        "tool",
        "openai",
        "anthropic",
        "huggingface",
        "tokenizer",
        "transformers",
    },
    "computer_engineering": {
        "algorithm",
        "complexity",
        "o(",
        "binary",
        "tree",
        "graph",
        "linked list",
        "stack",
        "queue",
        "hash",
        "sort",
        "binary search",
        "tcp",
        "socket",
        "thread",
        "mutex",
        "semaphore",
        "malloc",
        "pointer",
        "memory",
        "concurrency",
        "distributed",
    },
}

K8S_HINTS = {"apiVersion", "kind:", "Deployment", "Service", "Ingress", "kubectl", "helm"}


def _score_domain(text: str) -> dict[str, int]:
    lowered = text.lower()
    return {domain: sum(1 for kw in keywords if kw in lowered) for domain, keywords in DOMAIN_KEYWORDS.items()}


def _pick_highest(scores: dict[str, int]) -> str | None:
    if not scores:
        return None
    max_score = max(scores.values())
    if max_score <= 0:
        return None
    top = [domain for domain, score in scores.items() if score == max_score]
    if len(top) == 1:
        return top[0]
    return None


def _break_tie_by_message(top_domains: list[str], user_message: str) -> str:
    message_scores = _score_domain(user_message)
    best_domain = top_domains[0]
    best_score = -1
    for domain in top_domains:
        score = message_scores.get(domain, 0)
        if score > best_score:
            best_score = score
            best_domain = domain
    return best_domain


def detect_domain(file_path: str, file_content: str, user_message: str, selected_text: str = "") -> str:
    path = Path(file_path or "")
    suffix = path.suffix.lower()
    name = path.name

    # Step 1: extension-first priority rules.
    if suffix in {".tsx", ".jsx", ".vue", ".html", ".css", ".scss"}:
        return "frontend"
    if name == "Dockerfile":
        return "devops"
    if suffix in {".tf", ".hcl"}:
        return "devops"
    if suffix == ".ipynb":
        return "data_science"
    if suffix in {".rs", ".c", ".cpp"}:
        return "computer_engineering"
    if suffix in {".yaml", ".yml"}:
        yaml_text = f"{file_content}\n{selected_text}\n{user_message}"
        if any(hint.lower() in yaml_text.lower() for hint in K8S_HINTS):
            return "devops"

    # Step 2: ambiguous source files use content scoring.
    if suffix in {".py", ".js", ".ts"}:
        combined = "\n".join([file_content or "", selected_text or ""])
        scores = _score_domain(combined)
        max_score = max(scores.values()) if scores else 0

        if max_score > 0:
            top_domains = [domain for domain, score in scores.items() if score == max_score]
            if len(top_domains) == 1:
                return top_domains[0]
            return _break_tie_by_message(top_domains, user_message)

    # Step 3: fallback to user message only.
    msg_scores = _score_domain(user_message or "")
    picked = _pick_highest(msg_scores)
    if picked:
        return picked

    # Step 4: safe default.
    return "backend"


__all__ = ["detect_domain", "get_system_prompt", "DOMAINS"]
