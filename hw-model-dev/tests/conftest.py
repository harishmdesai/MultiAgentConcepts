from __future__ import annotations

import shutil
from pathlib import Path

import pytest


REPO_ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture()
def workspace_copy(tmp_path: Path) -> Path:
    for name in [".github", "agents", "input", "outputs", "src", "templates"]:
        source = REPO_ROOT / name
        destination = tmp_path / name
        if source.is_dir():
            shutil.copytree(source, destination)
        else:
            shutil.copy2(source, destination)

    for file_name in ["README.md", "requirements.txt", ".gitignore"]:
        shutil.copy2(REPO_ROOT / file_name, tmp_path / file_name)

    for generated_file in [
        tmp_path / "outputs" / "requirements" / "generated_requirements.md",
        tmp_path / "outputs" / "requirements" / "generated_requirements.json",
        tmp_path / "outputs" / "design" / "generated_design.md",
        tmp_path / "outputs" / "reports" / "validation_report.md",
        tmp_path / "outputs" / "reports" / "final_report.md",
        tmp_path / "outputs" / "reports" / "run_summary.json",
        tmp_path / "outputs" / "logs" / "orchestrator.log",
        tmp_path / "src" / "sim_model" / "generated_model.py",
        tmp_path / "tests" / "generated" / "test_generated_model.py",
    ]:
        if generated_file.exists():
            generated_file.unlink()

    return tmp_path
