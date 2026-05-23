from __future__ import annotations

import json
import logging
import re
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import yaml
from pypdf import PdfReader


SUPPORTED_CIRCUIT_EXTENSIONS = {".asc", ".cir", ".net", ".sp", ".spi", ".txt"}
SUPPORTED_REFERENCE_EXTENSIONS = {".md", ".txt", ".pdf"}
SUPPORTED_CIRCUIT_DOCUMENT_EXTENSIONS = SUPPORTED_CIRCUIT_EXTENSIONS | {".pdf"}
COMPONENT_NAMES = {
    "R": "resistor",
    "C": "capacitor",
    "L": "inductor",
    "V": "voltage_source",
    "I": "current_source",
    "D": "diode",
    "Q": "transistor",
    "M": "mosfet",
    "X": "subcircuit",
}


def utc_timestamp() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def resolve_path(workspace_root: Path, path_value: str | Path) -> Path:
    path = Path(path_value)
    if path.is_absolute():
        return path
    return (workspace_root / path).resolve()


def ensure_directory(path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)


def load_yaml(path: Path) -> dict[str, Any]:
    with path.open("r", encoding="utf-8") as handle:
        data = yaml.safe_load(handle)
    if not isinstance(data, dict):
        raise ValueError(f"Expected YAML mapping in {path}")
    return data


def write_text(path: Path, content: str) -> None:
    ensure_directory(path)
    path.write_text(content, encoding="utf-8")


def write_json(path: Path, payload: dict[str, Any]) -> None:
    ensure_directory(path)
    path.write_text(json.dumps(payload, indent=2), encoding="utf-8")


def load_json(path: Path) -> dict[str, Any]:
    with path.open("r", encoding="utf-8") as handle:
        data = json.load(handle)
    if not isinstance(data, dict):
        raise ValueError(f"Expected JSON object in {path}")
    return data


def read_text(path: Path) -> str:
    suffix = path.suffix.lower()
    if suffix == ".pdf":
        return read_pdf_text(path)
    if suffix not in SUPPORTED_REFERENCE_EXTENSIONS and suffix not in SUPPORTED_CIRCUIT_DOCUMENT_EXTENSIONS:
        raise ValueError(
            f"Unsupported text input '{path.name}'. The pipeline currently supports: "
            f"{sorted(SUPPORTED_REFERENCE_EXTENSIONS | SUPPORTED_CIRCUIT_DOCUMENT_EXTENSIONS)}"
        )
    return path.read_text(encoding="utf-8")


def read_pdf_text(path: Path) -> str:
    reader = PdfReader(str(path))
    extracted_pages = [page.extract_text() or "" for page in reader.pages]
    text = "\n".join(extracted_pages).strip()
    if not text:
        raise ValueError(
            f"No extractable text found in PDF '{path.name}'. If the PDF is scanned, add an OCR-generated text companion."
        )
    return text


def load_document(path: Path, kind: str, purpose: str | None = None) -> dict[str, Any]:
    text = read_text(path)
    return {
        "path": str(path),
        "name": path.name,
        "suffix": path.suffix.lower(),
        "kind": kind,
        "purpose": purpose or kind,
        "text": text,
    }


def parse_circuit_file(path: Path) -> dict[str, Any]:
    text = read_text(path)
    lines = text.splitlines()
    components_by_type: dict[str, int] = {}

    for line in lines:
        stripped = line.strip()
        if not stripped or stripped.startswith(("*", ";", "#", ".")):
            continue
        match = re.match(r"^([A-Za-z])", stripped)
        if not match:
            continue
        prefix = match.group(1).upper()
        component_name = COMPONENT_NAMES.get(prefix, "unknown")
        components_by_type[component_name] = components_by_type.get(component_name, 0) + 1

    preview = "\n".join(lines[:10]).strip()
    return {
        "path": str(path),
        "name": path.name,
        "suffix": path.suffix.lower(),
        "line_count": len(lines),
        "component_count": sum(components_by_type.values()),
        "components_by_type": components_by_type,
        "preview": preview,
        "text": text,
    }


def parse_circuit_document(path: Path) -> dict[str, Any]:
    suffix = path.suffix.lower()
    if suffix in SUPPORTED_CIRCUIT_EXTENSIONS:
        return parse_circuit_file(path)

    document = load_document(path, kind="circuit")
    text = document["text"]
    tokens = re.findall(r"\b([RCLVIDQMX]\w+)\b", text, flags=re.IGNORECASE)
    components_by_type: dict[str, int] = {}
    for token in tokens:
        prefix = token[0].upper()
        component_name = COMPONENT_NAMES.get(prefix, "unknown")
        components_by_type[component_name] = components_by_type.get(component_name, 0) + 1

    lines = text.splitlines()
    document.update(
        {
            "line_count": len(lines),
            "component_count": sum(components_by_type.values()),
            "components_by_type": components_by_type,
            "preview": "\n".join(lines[:10]).strip(),
            "extraction_note": "Circuit PDF was interpreted from extracted text. Image-only schematics need OCR for reliable results.",
        }
    )
    return document


def configure_logging(log_path: Path) -> None:
    ensure_directory(log_path)
    logger = logging.getLogger()
    logger.setLevel(logging.INFO)
    logger.handlers.clear()

    formatter = logging.Formatter("%(asctime)s | %(levelname)s | %(message)s")

    file_handler = logging.FileHandler(log_path, encoding="utf-8")
    file_handler.setFormatter(formatter)
    logger.addHandler(file_handler)

    stream_handler = logging.StreamHandler()
    stream_handler.setFormatter(formatter)
    logger.addHandler(stream_handler)


def require_keys(container: dict[str, Any], keys: list[str], scope: str) -> None:
    missing = [key for key in keys if key not in container]
    if missing:
        raise ValueError(f"Missing required keys in {scope}: {', '.join(missing)}")


def workspace_relative(path: Path, workspace_root: Path) -> str:
    try:
        return str(path.resolve().relative_to(workspace_root.resolve()))
    except ValueError:
        return str(path.resolve())


def strip_code_fences(text: str) -> str:
    stripped = text.strip()
    if not stripped.startswith("```"):
        return stripped

    lines = stripped.splitlines()
    if lines and lines[0].startswith("```"):
        lines = lines[1:]
    if lines and lines[-1].strip() == "```":
        lines = lines[:-1]
    return "\n".join(lines).strip()


def normalize_input_entry(entry: str | dict[str, Any], default_kind: str) -> dict[str, Any]:
    if isinstance(entry, str):
        return {"path": entry, "kind": default_kind}
    if isinstance(entry, dict) and "path" in entry:
        normalized = dict(entry)
        normalized.setdefault("kind", default_kind)
        return normalized
    raise ValueError(f"Unsupported input entry for {default_kind}: {entry!r}")
