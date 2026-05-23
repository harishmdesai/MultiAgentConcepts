from __future__ import annotations

from dataclasses import dataclass, field
from typing import Dict


@dataclass(slots=True)
class SimulationConfig:
    gain: float = 1.0
    bias: float = 0.0
    saturation_low: float = 0.0
    saturation_high: float = 5.0


@dataclass(slots=True)
class SimulationInput:
    time: float
    dt: float
    signal: float


@dataclass(slots=True)
class SimulationResult:
    time: float
    output: float
    metadata: Dict[str, float | str | int] = field(default_factory=dict)

