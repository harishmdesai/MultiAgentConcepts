from __future__ import annotations

if __package__ is None or __package__ == "":
    import sys
    from pathlib import Path

    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import argparse
import logging
from pathlib import Path
from typing import Any

from agents import design_agent, implementation_agent, report_agent, requirement_agent, validation_agent
from agents.approval_gate import assert_requirements_approved, ensure_approval_file
from agents.common import (
    configure_logging,
    load_json,
    load_yaml,
    load_document,
    normalize_input_entry,
    parse_circuit_document,
    require_keys,
    resolve_path,
    utc_timestamp,
    write_json,
)
from agents.llm import build_pipeline_llm_client


def validate_task(task: dict[str, Any]) -> None:
    require_keys(task, ["task", "execution", "inputs", "model", "validation", "deliverables"], "task root")
    require_keys(task["task"], ["id", "title", "description"], "task.task")
    require_keys(task["execution"], ["mode", "pipeline_stage", "target_language", "allow_generated_changes", "llm"], "task.execution")
    require_keys(task["execution"]["llm"], ["provider", "model"], "task.execution.llm")
    require_keys(task["inputs"], ["circuit", "references"], "task.inputs")
    require_keys(task["model"], ["name", "implementation_notes"], "task.model")
    require_keys(task["validation"], ["required_interfaces", "objectives"], "task.validation")
    require_keys(
        task["deliverables"],
        [
            "requirements_doc",
            "requirements_json",
            "design_doc",
            "validation_report",
            "final_report",
            "run_summary",
            "generated_model",
            "generated_test",
        ],
        "task.deliverables",
    )

    if "approval" in task:
        require_keys(task["approval"], ["requirements"], "task.approval")
        require_keys(task["approval"]["requirements"], ["required", "approval_file"], "task.approval.requirements")

    if task["execution"]["mode"] != "agentic":
        raise ValueError("This repository now supports only execution.mode=agentic")
    if task["execution"]["llm"]["provider"] != "openai":
        raise ValueError("This repository now requires execution.llm.provider=openai")
    if task["execution"]["pipeline_stage"] not in {"auto", "requirements", "full"}:
        raise ValueError("execution.pipeline_stage must be one of: auto, requirements, full")


def load_inputs(task: dict[str, Any], workspace_root: Path) -> dict[str, Any]:
    circuit_entry = normalize_input_entry(task["inputs"]["circuit"], default_kind="circuit")
    circuit_path = resolve_path(workspace_root, circuit_entry["path"])
    if not circuit_path.exists():
        raise FileNotFoundError(f"Circuit input not found: {circuit_path}")

    reference_payloads: list[dict[str, Any]] = []
    for reference_entry in task["inputs"]["references"]:
        normalized = normalize_input_entry(reference_entry, default_kind="reference")
        reference_path = resolve_path(workspace_root, normalized["path"])
        if not reference_path.exists():
            raise FileNotFoundError(f"Reference input not found: {reference_path}")
        reference_payloads.append(
            load_document(reference_path, kind=normalized["kind"], purpose=normalized.get("purpose"))
        )

    return {
        "circuit": parse_circuit_document(circuit_path),
        "references": reference_payloads,
    }


def check_requirements_quality(requirements_state: dict[str, Any]) -> None:
    if not requirements_state["requirements"]:
        raise ValueError("Requirement Agent produced no requirements")


def check_design_coverage(state: dict[str, Any]) -> None:
    if len(state["design"]["traceability_rows"]) < len(state["requirements"]["requirements"]):
        raise ValueError("Design traceability does not cover all requirements")


def check_allowed_file_changes(state: dict[str, Any]) -> None:
    allowed_roots = state["task"]["execution"]["allow_generated_changes"]
    for relative_path in state["implementation"]["changed_files"]:
        normalized = Path(relative_path).as_posix()
        if not any(normalized.startswith(Path(root).as_posix()) for root in allowed_roots):
            raise ValueError(f"Generated file escapes allow-list: {relative_path}")


def check_validation_results(state: dict[str, Any]) -> None:
    if state["validation"]["status"] == "failed":
        raise ValueError("Validation Agent reported a failed run")


def write_run_summary(state: dict[str, Any]) -> None:
    workspace_root = Path(state["workspace_root"])
    summary_path = resolve_path(workspace_root, state["task"]["deliverables"]["run_summary"])
    payload = {
        "status": state["status"],
        "task_id": state["task"]["task"]["id"],
        "mode": state["task"]["execution"]["mode"],
        "run_id": state["run"]["id"],
        "started_at": state["run"]["started_at"],
        "completed_at": utc_timestamp(),
        "artifacts": {
            "requirements": state["requirements"]["document_path"],
            "requirements_json": state["requirements"]["json_path"],
            "design": state["design"]["document_path"],
            "validation": state["validation"]["document_path"],
            "report": state["report"]["document_path"],
            "generated_model": state["implementation"]["generated_model_path"],
            "generated_test": state["validation"].get("generated_test_path", ""),
        },
    }
    write_json(summary_path, payload)


def _build_pending_phase(phase_name: str) -> dict[str, Any]:
    return {"status": "pending", "document_path": "", "phase": phase_name}


def _run_requirements_stage(state: dict[str, Any]) -> None:
    state["requirements"] = requirement_agent.run(state)
    check_requirements_quality(state["requirements"])
    state["approval"] = ensure_approval_file(state)


def _load_approved_requirements(state: dict[str, Any]) -> None:
    workspace_root = Path(state["workspace_root"])
    requirements_json_path = resolve_path(workspace_root, state["task"]["deliverables"]["requirements_json"])
    if not requirements_json_path.exists():
        raise FileNotFoundError(
            "Approved full-stage execution requires an existing requirements JSON artifact. "
            "Run the requirements stage first."
        )
    payload = load_json(requirements_json_path)
    state["requirements"] = {
        "status": "success",
        "summary": payload.get("summary", ""),
        "requirements": payload.get("requirements", []),
        "assumptions": payload.get("assumptions", []),
        "open_questions": payload.get("open_questions", []),
        "document_path": str(resolve_path(workspace_root, state["task"]["deliverables"]["requirements_doc"])),
        "json_path": str(requirements_json_path),
    }
    check_requirements_quality(state["requirements"])


def _run_full_stage(state: dict[str, Any]) -> None:
    state["approval"] = assert_requirements_approved(state)
    state["design"] = design_agent.run(state)
    check_design_coverage(state)

    state["implementation"] = implementation_agent.run(state)
    check_allowed_file_changes(state)

    state["validation"] = validation_agent.run(state)
    check_validation_results(state)


def run_pipeline(
    task_path: str | Path,
    workspace_root: str | Path | None = None,
    stage_override: str | None = None,
) -> dict[str, Any]:
    root = Path(workspace_root).resolve() if workspace_root else Path(__file__).resolve().parents[1]
    log_path = root / "outputs" / "logs" / "orchestrator.log"
    configure_logging(log_path)

    resolved_task_path = resolve_path(root, task_path)
    task = load_yaml(resolved_task_path)
    validate_task(task)
    if stage_override:
        task["execution"]["pipeline_stage"] = stage_override
    llm_client = build_pipeline_llm_client(task)

    logging.info("Agentic workflow started")
    state: dict[str, Any] = {
        "workspace_root": str(root),
        "task": task,
        "task_path": str(resolved_task_path),
        "llm_client": llm_client,
        "run": {
            "id": task["task"]["id"],
            "started_at": utc_timestamp(),
        },
        "status": "running",
        "requirements": _build_pending_phase("requirements"),
        "approval": {"required": False, "approved": True, "path": None},
        "design": _build_pending_phase("design"),
        "implementation": {"status": "pending", "changed_files": [], "generated_model_path": ""},
        "validation": _build_pending_phase("validation"),
        "report": _build_pending_phase("report"),
    }

    try:
        state["inputs"] = load_inputs(task, root)

        stage = task["execution"]["pipeline_stage"]
        if stage == "full":
            _load_approved_requirements(state)
            _run_full_stage(state)
            state["status"] = "success"
        else:
            _run_requirements_stage(state)

        if stage == "requirements":
            state["status"] = "awaiting_approval" if state["approval"]["required"] else "success"
        elif stage == "auto" and state["approval"]["required"] and not state["approval"]["approved"]:
            state["status"] = "awaiting_approval"
        elif stage != "full":
            _run_full_stage(state)
            state["status"] = "success"

        state["report"] = report_agent.run(state)
        write_run_summary(state)
        logging.info("Agentic workflow finished with status %s", state["status"])
        return state
    except Exception:
        state["status"] = "failed"
        logging.exception("Agentic workflow failed")
        failure_summary_path = resolve_path(root, task["deliverables"]["run_summary"])
        write_json(
            failure_summary_path,
            {
                "status": "failed",
                "task_id": task["task"]["id"],
                "mode": task["execution"]["mode"],
                "run_id": state["run"]["id"],
                "failed_at": utc_timestamp(),
            },
        )
        raise


def main() -> int:
    parser = argparse.ArgumentParser(description="Run the live multi-agent workflow.")
    parser.add_argument("--task", required=True, help="Path to the task_request.yaml file")
    parser.add_argument(
        "--stage",
        choices=["auto", "requirements", "full"],
        default=None,
        help="Optional pipeline stage override.",
    )
    parser.add_argument(
        "--workspace-root",
        default=None,
        help="Optional workspace root override, mainly useful for tests or isolated runs.",
    )
    args = parser.parse_args()

    state = run_pipeline(args.task, workspace_root=args.workspace_root, stage_override=args.stage)
    return 0 if state["status"] in {"success", "awaiting_approval"} else 1


if __name__ == "__main__":
    raise SystemExit(main())
