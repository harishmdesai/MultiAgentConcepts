from __future__ import annotations

import logging
import os
import subprocess
from pathlib import Path
from typing import Any

from agents.common import resolve_path, strip_code_fences, workspace_relative, write_text
from agents.llm import PipelineLlmRequest


def run(state: dict[str, Any]) -> dict[str, Any]:
    logging.info("Validation Agent started")

    workspace_root = Path(state["workspace_root"])
    task = state["task"]
    llm_client = state["llm_client"]

    plan_payload = llm_client.generate_validation_plan(
        PipelineLlmRequest(
            task=task,
            inputs=state["inputs"],
            requirements=state["requirements"],
            design=state["design"],
            implementation=state["implementation"],
            approval=state["approval"],
        )
    )

    generated_test_path = resolve_path(workspace_root, task["deliverables"]["generated_test"])
    generated_test_code = strip_code_fences(plan_payload["generated_test_code"]) + "\n"
    write_text(generated_test_path, generated_test_code)

    completed = subprocess.run(
        [
            "python",
            "-m",
            "pytest",
            str(generated_test_path),
            "-q",
        ],
        cwd=workspace_root,
        env={
            **os.environ,
            "PYTHONPATH": (
                str(workspace_root / "src")
                if not os.environ.get("PYTHONPATH")
                else str(workspace_root / "src") + os.pathsep + os.environ["PYTHONPATH"]
            ),
        },
        capture_output=True,
        text=True,
        check=False,
    )

    evaluation_input = {
        "generated_test_path": str(generated_test_path),
        "generated_test_code": generated_test_code,
        "generated_test_markdown": plan_payload.get("generated_test_markdown", ""),
        "validation_focus_areas": plan_payload.get("validation_focus_areas", []),
        "pytest_returncode": completed.returncode,
        "pytest_stdout": completed.stdout,
        "pytest_stderr": completed.stderr,
    }

    evaluation_payload = llm_client.evaluate_validation(
        PipelineLlmRequest(
            task=task,
            inputs=state["inputs"],
            requirements=state["requirements"],
            design=state["design"],
            implementation=state["implementation"],
            validation=evaluation_input,
            approval=state["approval"],
        )
    )

    output_path = resolve_path(workspace_root, task["deliverables"]["validation_report"])
    write_text(output_path, evaluation_payload["validation_report_markdown"].strip() + "\n")

    status = evaluation_payload["status"]
    if completed.returncode != 0 and status == "success":
        status = "warning"

    logging.info("Validation Agent completed with status %s", status)
    return {
        "status": status,
        "summary": plan_payload.get("summary", ""),
        "document_path": str(output_path),
        "generated_test_path": str(generated_test_path),
        "generated_test_code": generated_test_code,
        "generated_test_markdown": plan_payload.get("generated_test_markdown", ""),
        "validation_focus_areas": plan_payload.get("validation_focus_areas", []),
        "pytest_returncode": completed.returncode,
        "pytest_stdout": completed.stdout,
        "pytest_stderr": completed.stderr,
        "findings": evaluation_payload.get("findings", []),
        "gaps": evaluation_payload.get("gaps", []),
        "recommendations": evaluation_payload.get("recommendations", []),
        "changed_files": [workspace_relative(generated_test_path, workspace_root)],
    }
