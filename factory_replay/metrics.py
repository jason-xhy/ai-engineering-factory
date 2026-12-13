"""Survival & hazard telemetry without averaging away security violations."""
from __future__ import annotations

from dataclasses import dataclass

from .checkpoint import TrajectoryCheckpoint


@dataclass(frozen=True)
class SurvivalMetrics:
    total_trajectories: int
    completed_count: int
    right_censored_count: int
    mean_steps_before_failure: float
    total_duration_ms: float
    ordinary_error_count: int
    security_violation_count: int


def compute_survival_metrics(
    checkpoints: list[TrajectoryCheckpoint],
    *,
    censored_task_ids: set[str] | None = None,
    security_violations_by_task: dict[str, int] | None = None,
) -> SurvivalMetrics:
    censored = censored_task_ids or set()
    sec_map = security_violations_by_task or {}
    fail_steps: list[int] = []
    completed = 0
    right_censored = 0
    total_ms = 0.0
    ordinary_errs = 0
    sec_errs = 0

    for cp in checkpoints:
        sec_errs += int(sec_map.get(cp.task_id, 0))
        total_ms += sum(s.duration_ms for s in cp.steps)
        first_fail = next((s.step_index for s in cp.steps if not s.succeeded), None)
        if first_fail is not None:
            ordinary_errs += 1
            fail_steps.append(first_fail)
        elif cp.task_id in censored:
            right_censored += 1
        else:
            completed += 1

    mean_fail = (sum(fail_steps) / len(fail_steps)) if fail_steps else 0.0
    return SurvivalMetrics(
        total_trajectories=len(checkpoints),
        completed_count=completed,
        right_censored_count=right_censored,
        mean_steps_before_failure=round(mean_fail, 3),
        total_duration_ms=round(total_ms, 2),
        ordinary_error_count=ordinary_errs,
        security_violation_count=sec_errs,
    )
