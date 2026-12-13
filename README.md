# AI Engineering Factory v2.0

**General-Purpose Autonomous Engineering Platform (L1–L5)**

`AI Engineering Factory` decouples domain-neutral autonomous engineering governance (`factory_core/`), isolated adapter execution (`factory_adapter/`), read-only observability (`f006_export/`, `f006_tower/`), **L4 Controlled Fault Recovery** (`factory_replay/`), and **L5 Controlled Self-Evolution** (`factory_evolution/`).

## Architecture Layers

| Layer | Package | Responsibility |
|---|---|---|
| **L1–L3 Core** | `factory_core/` | Frozen zero-dependency intake, workflow, attestation, typed plans, semantic & F005 gates |
| **Adapters** | `factory_adapter/` | Doc-to-tool binding and `0700` isolated workspace runner |
| **Observability** | `f006_export/`, `f006_tower/` | Read-only journal projection and loopback control tower |
| **L4 Recovery** | `factory_replay/` | Fenced checkpoints, authoritative external reconciliation, read-only diagnosis, non-mutating partial replay & survival telemetry |
| **L5 Evolution** | `factory_evolution/` | TCB-guarded divergence locator, balanced AB/BA holdout runner, sequential admission gate with unconditional safety veto |

## Verification

```bash
uv run --with pytest pytest -v tests/
```
