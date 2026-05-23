from __future__ import annotations

import json
from dataclasses import dataclass
from typing import Any


@dataclass(slots=True)
class PipelineLlmRequest:
    task: dict[str, Any]
    inputs: dict[str, Any]
    requirements: dict[str, Any] | None = None
    design: dict[str, Any] | None = None
    implementation: dict[str, Any] | None = None
    validation: dict[str, Any] | None = None
    approval: dict[str, Any] | None = None


class PipelineLlmClient:
    def generate_requirements(self, request: PipelineLlmRequest) -> dict[str, Any]:
        raise NotImplementedError

    def generate_design(self, request: PipelineLlmRequest) -> dict[str, Any]:
        raise NotImplementedError

    def generate_implementation(self, request: PipelineLlmRequest) -> dict[str, Any]:
        raise NotImplementedError

    def generate_validation_plan(self, request: PipelineLlmRequest) -> dict[str, Any]:
        raise NotImplementedError

    def evaluate_validation(self, request: PipelineLlmRequest) -> dict[str, Any]:
        raise NotImplementedError

    def generate_final_report(self, request: PipelineLlmRequest) -> dict[str, Any]:
        raise NotImplementedError


class OpenAiPipelineLlmClient(PipelineLlmClient):
    def __init__(self, model: str, max_output_tokens: int) -> None:
        from openai import OpenAI

        self.client = OpenAI()
        self.model = model
        self.max_output_tokens = max_output_tokens

    def generate_requirements(self, request: PipelineLlmRequest) -> dict[str, Any]:
        return self._json_response(
            instructions=(
                "You are a hardware simulation requirements agent. "
                "Read the circuit and support documents carefully, infer requirements conservatively, "
                "capture settling-time and switch-state behavior where relevant, preserve source traceability, "
                "and write a review-ready markdown document plus structured JSON fields."
            ),
            prompt=_render_requirements_prompt(request),
        )

    def generate_design(self, request: PipelineLlmRequest) -> dict[str, Any]:
        return self._json_response(
            instructions=(
                "You are a hardware simulation design agent. "
                "Convert approved requirements into a concrete design for a Python hardware simulation model. "
                "Provide architecture, interfaces, behavioral notes, error handling, traceability, and a full markdown design document."
            ),
            prompt=_render_design_prompt(request),
        )

    def generate_implementation(self, request: PipelineLlmRequest) -> dict[str, Any]:
        return self._json_response(
            instructions=(
                "You are a hardware simulation implementation agent. "
                "Produce production-style Python source code for the generated model and package init module. "
                "Return raw source strings only inside JSON fields, never markdown code fences."
            ),
            prompt=_render_implementation_prompt(request),
        )

    def generate_validation_plan(self, request: PipelineLlmRequest) -> dict[str, Any]:
        return self._json_response(
            instructions=(
                "You are a hardware simulation validation-planning agent. "
                "Create a focused pytest suite and a short rationale based on the approved requirements, design, and generated model."
            ),
            prompt=_render_validation_plan_prompt(request),
        )

    def evaluate_validation(self, request: PipelineLlmRequest) -> dict[str, Any]:
        return self._json_response(
            instructions=(
                "You are a hardware simulation validation-review agent. "
                "Evaluate the generated model using the supplied requirements, design, generated tests, and pytest results. "
                "Produce a pass/fail judgement, findings, gaps, recommendations, and a markdown validation report."
            ),
            prompt=_render_validation_evaluation_prompt(request),
        )

    def generate_final_report(self, request: PipelineLlmRequest) -> dict[str, Any]:
        return self._json_response(
            instructions=(
                "You are a workflow reporting agent. "
                "Summarize the end-to-end run, approval state, generated artifacts, validation outcome, key risks, and recommended next actions."
            ),
            prompt=_render_report_prompt(request),
        )

    def _json_response(self, instructions: str, prompt: str) -> dict[str, Any]:
        from openai import RateLimitError

        try:
            response = self.client.responses.create(
                model=self.model,
                instructions=instructions,
                input=prompt,
                text={"format": {"type": "json_object"}},
                max_output_tokens=self.max_output_tokens,
            )
        except RateLimitError as exc:
            error_code = _extract_openai_error_code(exc)
            if error_code == "insufficient_quota":
                raise RuntimeError(
                    "OpenAI API quota is exhausted for the configured project key "
                    f"while calling model '{self.model}'. Add credits or increase the "
                    "project/monthly spend limit, then retry the workflow."
                ) from exc
            raise RuntimeError(
                "OpenAI API rate limit was reached while calling model "
                f"'{self.model}'. Wait and retry, or reduce request volume."
            ) from exc

        return json.loads(response.output_text)


def build_pipeline_llm_client(task: dict[str, Any]) -> PipelineLlmClient:
    llm_cfg = task["execution"]["llm"]
    provider = llm_cfg["provider"]
    if provider != "openai":
        raise ValueError(
            f"Unsupported LLM provider '{provider}'. This repository now requires a live OpenAI-backed agent pipeline."
        )
    return OpenAiPipelineLlmClient(
        model=llm_cfg["model"],
        max_output_tokens=llm_cfg.get("max_output_tokens", 4000),
    )


def _extract_openai_error_code(exc: Exception) -> str | None:
    body = getattr(exc, "body", None)
    if isinstance(body, dict):
        error = body.get("error")
        if isinstance(error, dict):
            code = error.get("code")
            if isinstance(code, str):
                return code

    code = getattr(exc, "code", None)
    return code if isinstance(code, str) else None


def _compact_task_view(task: dict[str, Any]) -> dict[str, Any]:
    return {
        "task": task["task"],
        "execution": {
            "mode": task["execution"]["mode"],
            "pipeline_stage": task["execution"]["pipeline_stage"],
            "target_language": task["execution"]["target_language"],
            "allow_generated_changes": task["execution"]["allow_generated_changes"],
        },
        "model": task["model"],
        "validation": task["validation"],
    }


def _render_requirements_prompt(request: PipelineLlmRequest) -> str:
    inputs = request.inputs
    references = request.inputs["references"]
    return "\n\n".join(
        [
            "Task configuration:",
            json.dumps(_compact_task_view(request.task), indent=2),
            "Circuit document:",
            json.dumps(
                {
                    "name": inputs["circuit"]["name"],
                    "suffix": inputs["circuit"]["suffix"],
                    "preview": inputs["circuit"]["preview"],
                    "text": inputs["circuit"]["text"][:12000],
                },
                indent=2,
            ),
            "Support documents:",
            json.dumps(
                [
                    {
                        "name": reference["name"],
                        "purpose": reference.get("purpose", reference.get("kind", "reference")),
                        "text": reference["text"][:12000],
                    }
                    for reference in references
                ],
                indent=2,
            ),
            (
                "Return JSON with keys: summary, requirements, assumptions, open_questions, source_highlights, requirements_markdown. "
                "Each requirement item must include id, text, and source."
            ),
        ]
    )


def _render_design_prompt(request: PipelineLlmRequest) -> str:
    return "\n\n".join(
        [
            "Task configuration:",
            json.dumps(_compact_task_view(request.task), indent=2),
            "Approved requirements artifact:",
            json.dumps(request.requirements, indent=2),
            "Approval state:",
            json.dumps(request.approval or {}, indent=2),
            (
                "Return JSON with keys: summary, design_elements, interfaces, error_handling, traceability_rows, design_markdown. "
                "Each traceability row should have requirement_id, requirement_text, design_response."
            ),
        ]
    )


def _render_implementation_prompt(request: PipelineLlmRequest) -> str:
    return "\n\n".join(
        [
            "Task configuration:",
            json.dumps(_compact_task_view(request.task), indent=2),
            "Approved requirements artifact:",
            json.dumps(request.requirements, indent=2),
            "Design artifact:",
            json.dumps(request.design, indent=2),
            "Runtime module available to import from sim_model.runtime:",
            (
                "SimulationConfig(gain, bias, saturation_low, saturation_high), "
                "SimulationInput(time, dt, signal), "
                "SimulationResult(time, output, metadata)"
            ),
            (
                "Return JSON with keys: summary, generated_model_code, package_init_code, changed_files_summary, implementation_notes. "
                "The generated_model_code must define MODEL_ID, MODEL_NAME, and a SimulationModel class with reset, simulate_step, and run_sequence methods. "
                "Do not wrap code in markdown fences."
            ),
        ]
    )


def _render_validation_plan_prompt(request: PipelineLlmRequest) -> str:
    implementation = request.implementation or {}
    return "\n\n".join(
        [
            "Task configuration:",
            json.dumps(_compact_task_view(request.task), indent=2),
            "Requirements artifact:",
            json.dumps(request.requirements, indent=2),
            "Design artifact:",
            json.dumps(request.design, indent=2),
            "Generated model code:",
            implementation.get("generated_model_code", "")[:16000],
            (
                "Return JSON with keys: summary, validation_focus_areas, generated_test_code, generated_test_markdown. "
                "The generated_test_code must be a runnable pytest module and must not include markdown fences."
            ),
        ]
    )


def _render_validation_evaluation_prompt(request: PipelineLlmRequest) -> str:
    validation = request.validation or {}
    return "\n\n".join(
        [
            "Task configuration:",
            json.dumps(_compact_task_view(request.task), indent=2),
            "Requirements artifact:",
            json.dumps(request.requirements, indent=2),
            "Design artifact:",
            json.dumps(request.design, indent=2),
            "Implementation summary:",
            json.dumps(
                {
                    "summary": (request.implementation or {}).get("summary", ""),
                    "changed_files": (request.implementation or {}).get("changed_files", []),
                },
                indent=2,
            ),
            "Generated validation test code:",
            validation.get("generated_test_code", "")[:16000],
            "Pytest results:",
            json.dumps(
                {
                    "returncode": validation.get("pytest_returncode"),
                    "stdout": validation.get("pytest_stdout", "")[:12000],
                    "stderr": validation.get("pytest_stderr", "")[:12000],
                },
                indent=2,
            ),
            (
                "Return JSON with keys: status, findings, gaps, recommendations, validation_report_markdown. "
                "Status must be success, warning, or failed."
            ),
        ]
    )


def _render_report_prompt(request: PipelineLlmRequest) -> str:
    return "\n\n".join(
        [
            "Task configuration:",
            json.dumps(_compact_task_view(request.task), indent=2),
            "Approval state:",
            json.dumps(request.approval or {}, indent=2),
            "Requirements artifact:",
            json.dumps(request.requirements or {}, indent=2),
            "Design artifact:",
            json.dumps(request.design or {}, indent=2),
            "Implementation artifact:",
            json.dumps(request.implementation or {}, indent=2),
            "Validation artifact:",
            json.dumps(request.validation or {}, indent=2),
            (
                "Return JSON with keys: summary, limitations, next_actions, final_report_markdown. "
                "The markdown should be ready to publish directly as the final report."
            ),
        ]
    )
