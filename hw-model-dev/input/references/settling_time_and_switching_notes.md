# Settling Time and Switching Notes

The simulation model should represent two switchable operating conditions:

- startup
- steady_state

Switch condition:

- Transition from `startup` to `steady_state` when the control enable is asserted and the output reaches the acceptable regulation band.

Settling time:

- The output should settle within the target regulation band within 2.0 ms after enable.
- Tests should capture both nominal settling and delayed-switch edge cases.

REQ: Represent startup and steady-state switching behavior in the simulation model.
REQ: Create validation tests that check settling-time expectations from the support documentation.

