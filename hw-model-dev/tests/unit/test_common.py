from __future__ import annotations

from pathlib import Path

from agents.common import parse_circuit_file


def test_parse_circuit_file_counts_supported_components(tmp_path: Path) -> None:
    circuit = tmp_path / "sample.cir"
    circuit.write_text(
        "\n".join(
            [
                "* simple sample",
                "V1 IN 0 DC 5",
                "R1 IN OUT 100",
                "C1 OUT 0 10u",
                ".end",
            ]
        ),
        encoding="utf-8",
    )

    summary = parse_circuit_file(circuit)

    assert summary["component_count"] == 3
    assert summary["components_by_type"]["voltage_source"] == 1
    assert summary["components_by_type"]["resistor"] == 1
    assert summary["components_by_type"]["capacitor"] == 1

