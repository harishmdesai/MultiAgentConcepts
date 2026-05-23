from __future__ import annotations

import logging
from pathlib import Path
from typing import Any

from agents.common import resolve_path, write_text
from agents.llm import PipelineLlmRequest


def run(state: dict[str, Any]) -> dict[str, Any]:
    logging.info("Report Agent started")

    workspace_root = Path(state["workspace_root"])
    task = state["task"]
    llm_client = state["llm_client"]

    payload = llm_client.generate_final_report(
        PipelineLlmRequest(
            task=task,
            inputs=state["inputs"],
            requirements=state["requirements"],
            design=state["design"],
            implementation=state["implementation"],
            validation=state["validation"],
            approval=state["approval"],
        )
    )

    output_path = resolve_path(workspace_root, task["deliverables"]["final_report"])
    write_text(output_path, payload["final_report_markdown"].strip() + "\n")

    logging.info("Report Agent completed")
    return {
        "status": "success",
        "summary": payload.get("summary", ""),
        "document_path": str(output_path),
        "limitations": payload.get("limitations", []),
        "next_actions": payload.get("next_actions", []),
    }
