from __future__ import annotations

import logging
from pathlib import Path
from typing import Any

from agents.common import resolve_path, write_json, write_text
from agents.llm import PipelineLlmRequest


def run(state: dict[str, Any]) -> dict[str, Any]:
    logging.info("Requirement Agent started")

    workspace_root = Path(state["workspace_root"])
    task = state["task"]
    llm_client = state["llm_client"]

    payload = llm_client.generate_requirements(
        PipelineLlmRequest(
            task=task,
            inputs=state["inputs"],
        )
    )

    output_path = resolve_path(workspace_root, task["deliverables"]["requirements_doc"])
    json_output_path = resolve_path(workspace_root, task["deliverables"]["requirements_json"])

    write_text(output_path, payload["requirements_markdown"].strip() + "\n")
    write_json(
        json_output_path,
        {
            "task_id": task["task"]["id"],
            "summary": payload.get("summary", ""),
            "requirements": payload.get("requirements", []),
            "assumptions": payload.get("assumptions", []),
            "open_questions": payload.get("open_questions", []),
            "source_highlights": payload.get("source_highlights", []),
        },
    )

    logging.info("Requirement Agent completed")
    return {
        "status": "success",
        "summary": payload.get("summary", ""),
        "requirements": payload.get("requirements", []),
        "assumptions": payload.get("assumptions", []),
        "open_questions": payload.get("open_questions", []),
        "source_highlights": payload.get("source_highlights", []),
        "document_path": str(output_path),
        "json_path": str(json_output_path),
    }
