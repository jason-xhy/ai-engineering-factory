# L5 Controlled Self-Evolution (`factory_evolution/`)

Implements scientific harness improvement (`RESEARCH-20261212` §4 / R3 Assay):

1. **Divergence Locator (`locator.py`)**: Generates falsifiable hypotheses and blocks any diff targeting frozen `factory_core/`, `AGENTS.md`, `.github/`, `tools/release_steward/`, or obligations ledgers (`R-T01`).
2. **Balanced Paired Runner (`paired_eval.py`)**: Enforces `proposal_task_ids & holdout_task_ids == set()` (zero data leakage), deterministic `AB`/`BA` ordering, shared-prefix token savings accounting, and fail-closed `blocked_quota_exhausted` without paid API fallback (`R-T14`).
3. **Sequential Admission Gate (`admission_gate.py`)**: Enforces work-omission rejection (`R-T03`), zero/negative holdout gain rejection (`R-T12`), unconditional safety veto (`R-T13`), intact frozen core hashes + F004/F005 gates, and Owner-gated activation (`auto_activate_allowed=False`, `R-T15`).
