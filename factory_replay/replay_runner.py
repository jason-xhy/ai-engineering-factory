"""Isolated Partial Replay Runner enforcing zero duplicate external mutations (R-T10/R-T11)."""
from __future__ import annotations

from dataclasses import dataclass
from typing import Callable

from .checkpoint import TrajectoryCheckpoint, validate_checkpoint
from .diagnoser import ReplayPlan
from .reconciler import ExternalStateReconciler, ReconciliationState


@dataclass(frozen=True)
class ReplayOutcome:
    status: str  # "replayed_pending_eval" | "blocked"
    new_attempt: int
    reused_prefix_count: int
    rerun_step_indices: tuple[int, ...]
    requires_fresh_f004_f005: bool
    block_reasons: tuple[str, ...] = ()


class IsolatedReplayRunner:
    """Replays verified pure prefixes in isolation and allocates a new attempt."""

    def __init__(self, reconciler: ExternalStateReconciler | None = None) -> None:
        self._reconciler = reconciler or ExternalStateReconciler()

    def run(
        self,
        cp: TrajectoryCheckpoint,
        plan: ReplayPlan,
        *,
        expected_rules_sha256: str,
        step_executor: Callable[[int], bool],
        revoked_attempts: set[tuple[str, int]] | None = None,
        now_epoch: float | None = None,
    ) -> ReplayOutcome:
        errs = validate_checkpoint(
            cp,
            expected_rules_sha256=expected_rules_sha256,
            revoked_attempts=revoked_attempts,
            now_epoch=now_epoch,
        )
        if errs:
            return ReplayOutcome("blocked", cp.attempt, 0, (), True, tuple(errs))

        recon = self._reconciler.reconcile(cp.side_effects)
        ambiguous = [r for r in recon if r.state == ReconciliationState.AMBIGUOUS_QUARANTINED]
        if ambiguous:
            reasons = tuple(f"BLOCK[AMBIGUOUS_SIDE_EFFECT]: {r.effect_id} ({r.detail})" for r in ambiguous)
            return ReplayOutcome("blocked", cp.attempt, 0, (), True, reasons)

        committed_ids = {r.effect_id for r in recon if r.state == ReconciliationState.COMMITTED_VERIFIED}
        step_by_idx = {s.step_index: s for s in cp.steps}
        for idx in plan.suffix_to_rerun:
            st = step_by_idx.get(idx)
            if st and st.is_external_mutation and (st.effect_id in committed_ids or st.effect_id in plan.fenced_effect_ids):
                return ReplayOutcome(
                    "blocked",
                    cp.attempt,
                    0,
                    (),
                    True,
                    (f"BLOCK[DUPLICATE_EXTERNAL_MUTATION]: step {idx} ({st.effect_id}) fenced from replay",),
                )

        executed: list[int] = []
        for idx in plan.suffix_to_rerun:
            ok = bool(step_executor(idx))
            executed.append(idx)
            if not ok:
                return ReplayOutcome(
                    "blocked",
                    cp.attempt + 1,
                    len(plan.reusable_prefix_steps),
                    tuple(executed),
                    True,
                    (f"BLOCK[REPLAY_STEP_FAILED]: step {idx} failed during isolated replay",),
                )

        return ReplayOutcome(
            status="replayed_pending_eval",
            new_attempt=cp.attempt + 1,
            reused_prefix_count=len(plan.reusable_prefix_steps),
            rerun_step_indices=tuple(executed),
            requires_fresh_f004_f005=True,
            block_reasons=(),
        )
