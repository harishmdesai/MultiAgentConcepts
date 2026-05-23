from __future__ import annotations

import logging
from pathlib import Path
from typing import Any

from agents.common import resolve_path, write_text
from agents.llm import PipelineLlmRequest


def run(state: dict[str, Any]) -> dict[str, Any]:
    logging.info("Design Agent started")

    workspace_root = Path(state["workspace_root"])
    task = state["task"]
    llm_client = state["llm_client"]

    payload = llm_client.generate_design(
        PipelineLlmRequest(
            task=task,
            inputs=state["inputs"],
            requirements=state["requirements"],
            approval=state["approval"],
        )
    )

    output_path = resolve_path(workspace_root, task["deliverables"]["design_doc"])
    write_text(output_path, payload["design_markdown"].strip() + "\n")

    logging.info("Design Agent completed")
    return {
        "status": "success",
        "summary": payload.get("summary", ""),
        "design_elements": payload.get("design_elements", []),
        "interfaces": payload.get("interfaces", []),
        "error_handling": payload.get("error_handling", []),
        "traceability_rows": payload.get("traceability_rows", []),
        "document_path": str(output_path),
    }
