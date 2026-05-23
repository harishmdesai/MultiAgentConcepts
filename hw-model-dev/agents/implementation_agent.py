from __future__ import annotations

import logging
from pathlib import Path
from typing import Any

from agents.common import resolve_path, strip_code_fences, workspace_relative, write_text
from agents.llm import PipelineLlmRequest


def run(state: dict[str, Any]) -> dict[str, Any]:
    logging.info("Implementation Agent started")

    workspace_root = Path(state["workspace_root"])
    task = state["task"]
    llm_client = state["llm_client"]

    payload = llm_client.generate_implementation(
        PipelineLlmRequest(
            task=task,
            inputs=state["inputs"],
            requirements=state["requirements"],
            design=state["design"],
            approval=state["approval"],
        )
    )

    output_path = resolve_path(workspace_root, task["deliverables"]["generated_model"])
    model_package_path = resolve_path(workspace_root, "src/sim_model/__init__.py")

    generated_model_code = strip_code_fences(payload["generated_model_code"]) + "\n"
    package_init_code = strip_code_fences(payload["package_init_code"]) + "\n"
    write_text(output_path, generated_model_code)
    write_text(model_package_path, package_init_code)

    changed_files = [
        workspace_relative(output_path, workspace_root),
        workspace_relative(model_package_path, workspace_root),
    ]

    logging.info("Implementation Agent completed")
    return {
        "status": "success",
        "summary": payload.get("summary", ""),
        "changed_files": changed_files,
        "generated_model_path": str(output_path),
        "generated_model_code": generated_model_code,
        "package_init_code": package_init_code,
        "implementation_notes": payload.get("implementation_notes", []),
        "changed_files_summary": payload.get("changed_files_summary", []),
    }
