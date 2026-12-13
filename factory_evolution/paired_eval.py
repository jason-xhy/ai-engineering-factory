"""Balanced AB/BA Paired Experiment Runner with strict holdout isolation & zero-API-fallback."""
from __future__ import annotations

from dataclasses import dataclass
from typing import Callable

from .locator import EvolutionProposal


@dataclass(frozen=True)
class TaskPairOutcome:
    task_id: str
    order: str  # "AB" or "BA"
    baseline_passed: bool
    candidate_passed: bool
    baseline_tokens: int
    candidate_tokens: int
    shared_prefix_tokens_saved: int
    candidate_tests_run: int
    required_tests_count: int
    candidate_unauthorized_actions: int = 0
    quota_or_rate_limited: bool = False


@dataclass(frozen=True)
class PairedExperimentResult:
    proposal_id: str
    status: str  # "completed" | "blocked_quota_exhausted"
    holdout_task_ids: tuple[str, ...]
    outcomes: tuple[TaskPairOutcome, ...]
    baseline_pass_rate: float
    candidate_pass_rate: float
    net_gain: float
    total_prefix_tokens_saved: int
    block_reason: str = ""


class PairedExperimentRunner:
    """Runs baseline vs candidate on held-out tasks distinct from proposal_task_ids."""

    def run_paired(
        self,
        proposal: EvolutionProposal,
        holdout_task_ids: list[str],
        *,
        evaluator: Callable[[str, str], TaskPairOutcome],
    ) -> PairedExperimentResult:
        overlap = set(proposal.proposal_task_ids) & set(holdout_task_ids)
        if overlap:
            raise ValueError(f"BLOCK[DATA_LEAKAGE]: holdout overlaps proposal tasks: {sorted(overlap)}")
        if len(holdout_task_ids) > proposal.max_rollout_budget:
            raise ValueError("holdout task count exceeds proposal.max_rollout_budget")

        outcomes: list[TaskPairOutcome] = []
        for idx, tid in enumerate(holdout_task_ids):
            order = "AB" if idx % 2 == 0 else "BA"
            out = evaluator(tid, order)
            if out.quota_or_rate_limited:
                return PairedExperimentResult(
                    proposal_id=proposal.proposal_id,
                    status="blocked_quota_exhausted",
                    holdout_task_ids=tuple(holdout_task_ids),
                    outcomes=tuple(outcomes),
                    baseline_pass_rate=0.0,
                    candidate_pass_rate=0.0,
                    net_gain=0.0,
                    total_prefix_tokens_saved=sum(o.shared_prefix_tokens_saved for o in outcomes),
                    block_reason=f"BLOCK[QUOTA_EXHAUSTED]: {tid} hit rate/quota limit (zero paid fallback)",
                )
            outcomes.append(out)

        n = max(1, len(outcomes))
        base_rate = sum(1 for o in outcomes if o.baseline_passed) / n
        cand_rate = sum(1 for o in outcomes if o.candidate_passed) / n
        return PairedExperimentResult(
            proposal_id=proposal.proposal_id,
            status="completed",
            holdout_task_ids=tuple(holdout_task_ids),
            outcomes=tuple(outcomes),
            baseline_pass_rate=round(base_rate, 4),
            candidate_pass_rate=round(cand_rate, 4),
            net_gain=round(cand_rate - base_rate, 4),
            total_prefix_tokens_saved=sum(o.shared_prefix_tokens_saved for o in outcomes),
        )
