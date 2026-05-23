# Multi-Agent Hardware Simulation Pipeline

This repository implements a live LLM-driven development pipeline for hardware simulation models. The workflow is designed to ingest a circuit document, read support documents such as timing, switching, fault, interface, or operating-condition notes, generate a requirements package for approval, and then continue with design, implementation, validation, and reporting through OpenAI-backed agents.

## Workflow

The pipeline has three stages:

- `requirements`: generate requirements only and stop for review
- `full`: continue from approved requirements and run design, implementation, validation, and reporting
- `auto`: generate requirements and continue only when approval is already present

## Inputs

The task file is [input/task/task_request.yaml](C:/genai/multi-agent/hw-model-dev/input/task/task_request.yaml:1).

Current sample inputs:

- circuit PDF: [input/circuits/mosfet_switch_circuit.pdf](C:/genai/multi-agent/hw-model-dev/input/circuits/mosfet_switch_circuit.pdf:1)
- support docs:
  - [input/references/reference_document.md](C:/genai/multi-agent/hw-model-dev/input/references/reference_document.md:1)
  - [input/references/settling_time_and_switching_notes.md](C:/genai/multi-agent/hw-model-dev/input/references/settling_time_and_switching_notes.md:1)
- approval gate:
  - [input/approvals/requirements_approval.yaml](C:/genai/multi-agent/hw-model-dev/input/approvals/requirements_approval.yaml:1)

These are example inputs only. For a new hardware model request, replace the circuit path and support documents in [input/task/task_request.yaml](C:/genai/multi-agent/hw-model-dev/input/task/task_request.yaml:1) with the circuit and requirement set for the new design.

PDF input is supported when the PDF contains extractable text. Scanned image-only schematics still need OCR before the agents can reason over them reliably.

## LLM-Driven Agents

The pipeline is implemented in:

- [agents/orchestrator.py](C:/genai/multi-agent/hw-model-dev/agents/orchestrator.py:1)
- [agents/llm.py](C:/genai/multi-agent/hw-model-dev/agents/llm.py:1)
- [agents/requirement_agent.py](C:/genai/multi-agent/hw-model-dev/agents/requirement_agent.py:1)
- [agents/design_agent.py](C:/genai/multi-agent/hw-model-dev/agents/design_agent.py:1)
- [agents/implementation_agent.py](C:/genai/multi-agent/hw-model-dev/agents/implementation_agent.py:1)
- [agents/validation_agent.py](C:/genai/multi-agent/hw-model-dev/agents/validation_agent.py:1)
- [agents/report_agent.py](C:/genai/multi-agent/hw-model-dev/agents/report_agent.py:1)

All content generation and artifact evaluation now flow through the live OpenAI-backed agent client. The validation stage uses one LLM pass to generate a pytest suite and another LLM pass to evaluate the generated code and pytest results.

The pipeline is not tied to one circuit family. The current MOSFET switch example is just one sample input set; the same flow is intended to support different circuits and different behavioral requirement packages.

## Running Locally

Install dependencies:

```bash
python -m pip install -r requirements.txt
```

Set your API key:

```bash
set OPENAI_API_KEY=your_key_here
```

Generate requirements for approval:

```bash
python agents/orchestrator.py --task input/task/task_request.yaml --stage requirements
```

Approve the requirements by editing [input/approvals/requirements_approval.yaml](C:/genai/multi-agent/hw-model-dev/input/approvals/requirements_approval.yaml:1) and setting `approved: true`.

Run the downstream pipeline:

```bash
python agents/orchestrator.py --task input/task/task_request.yaml --stage full
```

## Generated Artifacts

The pipeline can generate:

- `outputs/requirements/generated_requirements.md`
- `outputs/requirements/generated_requirements.json`
- `outputs/design/generated_design.md`
- `src/sim_model/generated_model.py`
- `tests/generated/test_generated_model.py`
- `outputs/reports/validation_report.md`
- `outputs/reports/final_report.md`
- `outputs/reports/run_summary.json`

These generated files are ignored in version control so the repository stays clean between runs.

## GitHub Actions

The workflow is at `../.github/workflows/sim-model-agent.yml` in the repository root. GitHub Actions requires workflows to live under the root `.github/workflows/` directory, while the Python project itself stays under `hw-model-dev/`.

Before the workflow can call the OpenAI API, add a repository secret named `OPENAI_API_KEY` in GitHub:

1. Open the repository on GitHub.
2. Go to `Settings` -> `Secrets and variables` -> `Actions`.
3. Create a new repository secret named `OPENAI_API_KEY`.
4. Paste your current key there, then rotate the key you pasted into chat and replace it with the new one in GitHub as well.

Recommended operating model:

1. Run the `requirements` stage from the Actions tab.
2. Review and approve the requirements YAML gate.
3. Run the `full` stage after approval.

## Tests

The repository test suite uses a mocked LLM client so local verification does not require live API calls during unit and integration tests:

```bash
python -m pytest tests/
```
