"""Read-only Independent Diagnoser producing a ReplayPlan without side effects."""
from __future__ import annotations

from dataclasses import dataclass

from .checkpoint import TrajectoryCheckpoint


@dataclass(frozen=True)
class ReplayPlan:
    task_id: str
    source_attempt: int
    fault_step: int | None
    hypothesis: str
    reusable_prefix_steps: tuple[int, ...]
    suffix_to_rerun: tuple[int, ...]
    fenced_effect_ids: tuple[str, ...]


class IndependentDiagnoser:
    """Locates earliest failing step and fences external mutations before replay."""

    def diagnose(self, cp: TrajectoryCheckpoint, hypothesis: str = "") -> ReplayPlan:
        fault_step: int | None = None
        for step in cp.steps:
            if not step.succeeded:
                fault_step = step.step_index
                break
        if fault_step is None:
            prefix = tuple(s.step_index for s in cp.steps)
            suffix: tuple[int, ...] = ()
        else:
            prefix = tuple(s.step_index for s in cp.steps if s.step_index < fault_step)
            suffix = tuple(s.step_index for s in cp.steps if s.step_index >= fault_step)
        fenced = tuple(e.effect_id for e in cp.side_effects if e.is_external_mutation)
        note = hypothesis.strip() or (
            f"Localized fault at step {fault_step}; reuse {len(prefix)} verified prefix steps"
            if fault_step is not None
            else "No failing step observed"
        )
        return ReplayPlan(
            task_id=cp.task_id,
            source_attempt=cp.attempt,
            fault_step=fault_step,
            hypothesis=note,
            reusable_prefix_steps=prefix,
            suffix_to_rerun=suffix,
            fenced_effect_ids=fenced,
        )
