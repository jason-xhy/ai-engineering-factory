# L4 Controlled Fault Recovery (`factory_replay/`)

Implements isolated partial replay (`RESEARCH-20261212` §6 / R5) over frozen `factory_core`:

1. **Fenced Checkpoints (`checkpoint.py`)**: Binds `(task_id, attempt, base_sha, rules_sha256, lease_until_epoch)` and rejects expired leases, revoked attempts, invalidated evidence, or rule drift (`R-T11`).
2. **External State Reconciliation (`reconciler.py`)**: Reconciles prior external mutations via authoritative probes into `NOT_EXECUTED`, `COMMITTED_VERIFIED`, or `AMBIGUOUS_QUARANTINED` (`R-T07`).
3. **Read-Only Diagnoser (`diagnoser.py`)**: Localizes earliest failing step and fences all external mutations without side effects.
4. **Isolated Replay Runner (`replay_runner.py`)**: Reuses verified pure prefix receipts, blocks duplicate external mutations (`R-T10`), allocates `attempt + 1`, and mandates fresh F004/F005 gates.
5. **Survival Metrics (`metrics.py`)**: Tracks failure steps, duration, and right-censoring while keeping security violations strictly separate from ordinary errors.
