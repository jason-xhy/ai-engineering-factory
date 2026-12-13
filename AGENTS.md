# AI Engineering Factory — Governance & Architecture Rules

1. **Four-Way Separation**: Capability, Data, Policy, and Configuration must remain strictly separated.
2. **Frozen Verification Core (`factory_core/*.py`)**: No upward imports from `factory_adapter`, `factory_replay`, `factory_evolution`, `f006_export`, or `f006_tower`. Core trust roots, F005 validators, and attestation primitives must not be modified by self-evolution proposals (`R-T01`).
3. **Independent Evaluation**: Builders and evolution proposers cannot self-approve. Every candidate requires F004 tests, intact `factory_core` SHA-256 digests, and an independent F005 architecture review (`validate_architecture_report`).
4. **External Side-Effect Reconciliation**: Uncertain external mutations must be quarantined (`AMBIGUOUS_QUARANTINED`) and never blindly retried (`R-T07`, `R-T10`).
5. **Owner-Gated Activation**: `SequentialAdmissionGate` never auto-activates admitted evolution candidates (`auto_activate_allowed=False`).
