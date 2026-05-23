from .runtime import SimulationConfig, SimulationInput, SimulationResult

MODEL_ID = None
MODEL_NAME = None
SimulationModel = None

try:
    from .generated_model import MODEL_ID as GENERATED_MODEL_ID
    from .generated_model import MODEL_NAME as GENERATED_MODEL_NAME
    from .generated_model import SimulationModel as GENERATED_SIMULATION_MODEL

    MODEL_ID = GENERATED_MODEL_ID
    MODEL_NAME = GENERATED_MODEL_NAME
    SimulationModel = GENERATED_SIMULATION_MODEL
except ImportError:
    pass

__all__ = [
    "MODEL_ID",
    "MODEL_NAME",
    "SimulationConfig",
    "SimulationInput",
    "SimulationModel",
    "SimulationResult",
]
