# Reference Notes

This reference document captures the minimum expectations for the LLM-driven hardware simulation pipeline across different circuit types.

REQ: Use LLM agents to interpret the circuit and support documents for requirement and design generation.
REQ: Generate a simulation model artifact in Python under `src/sim_model/`.
REQ: Preserve traceability from requirements to design and validation outputs.
REQ: Use LLM-generated validation logic and reporting to assess the produced model and tests.
REQ: Allow the pipeline to be reused with different circuit documents and different requirement sets by changing task inputs rather than changing the pipeline code.

## Design intent

- Represent the hardware behavior as a behavioral model suitable for early integration and iteration.
- Preserve clear extension points for richer solver-backed simulation later.
- Keep the generated outputs reviewable and approval-driven.
