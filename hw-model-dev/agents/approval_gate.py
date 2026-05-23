from __future__ import annotations

from pathlib import Path
from typing import Any

from agents.common import load_yaml, resolve_path, write_text


def ensure_approval_file(state: dict[str, Any]) -> dict[str, Any]:
    approval_cfg = state["task"].get("approval", {}).get("requirements", {})
    if not approval_cfg.get("required", False):
        return {"required": False, "approved": True, "path": None}

    workspace_root = Path(state["workspace_root"])
    approval_path = resolve_path(workspace_root, approval_cfg["approval_file"])
    if not approval_path.exists():
        template = "\n".join(
            [
                f"task_id: {state['task']['task']['id']}",
                f"requirements_doc: {state['task']['deliverables']['requirements_doc']}",
                "approved: false",
                'approved_by: ""',
                'approved_at: ""',
                'notes: "Set approved to true after requirement review."',
                "",
            ]
        )
        write_text(approval_path, template)

    approval = load_yaml(approval_path)
    return {
        "required": True,
        "approved": bool(approval.get("approved", False)),
        "approved_by": approval.get("approved_by", ""),
        "approved_at": approval.get("approved_at", ""),
        "notes": approval.get("notes", ""),
        "path": str(approval_path),
    }


def assert_requirements_approved(state: dict[str, Any]) -> dict[str, Any]:
    approval_state = ensure_approval_file(state)
    if approval_state["required"] and not approval_state["approved"]:
        raise PermissionError(
            "Requirements are not approved yet. Update the approval file and rerun the full stage."
        )
    return approval_state
