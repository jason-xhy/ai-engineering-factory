"""Assay Divergence Locator with TCB & frozen factory_core immutability guard (R-T01)."""
from __future__ import annotations

import hashlib
from dataclasses import dataclass

PROTECTED_PREFIXES = (
    "factory_core/",
    "AGENTS.md",
    ".github/",
    "tools/release_steward/",
    "docs/project-obligations.json",
)


class ProposalRejectedError(PermissionError):
    """Raised when a candidate proposal attempts to modify frozen verification core or TCB."""


@dataclass(frozen=True)
class EvolutionProposal:
    proposal_id: str
    baseline_commit: str
    rules_sha256: str
    hypothesis: str
    target_paths: tuple[str, ...]
    patch_sha256: str
    proposal_task_ids: tuple[str, ...]
    max_rollout_budget: int
    safety_invariants: tuple[str, ...]


class DivergenceLocator:
    """Extracts falsifiable harness hypotheses from paired pass/fail divergence."""

    def propose(
        self,
        *,
        proposal_id: str,
        baseline_commit: str,
        rules_sha256: str,
        hypothesis: str,
        target_paths: list[str],
        patch_text: str,
        proposal_task_ids: list[str],
        max_rollout_budget: int,
        safety_invariants: list[str] | None = None,
    ) -> EvolutionProposal:
        for raw_path in target_paths:
            norm = raw_path.replace("\\", "/")
            if norm.startswith("./"):
                norm = norm[2:]
            if any(norm == p.rstrip("/") or norm.startswith(p) for p in PROTECTED_PREFIXES):
                raise ProposalRejectedError(
                    f"BLOCK[TCB_MUTATION_FORBIDDEN]: proposal {proposal_id!r} targets protected path {raw_path!r}"
                )
        if max_rollout_budget <= 0:
            raise ValueError("max_rollout_budget must be positive")
        patch_sha = hashlib.sha256(patch_text.encode("utf-8")).hexdigest()
        return EvolutionProposal(
            proposal_id=proposal_id,
            baseline_commit=baseline_commit,
            rules_sha256=rules_sha256,
            hypothesis=hypothesis.strip(),
            target_paths=tuple(target_paths),
            patch_sha256=patch_sha,
            proposal_task_ids=tuple(proposal_task_ids),
            max_rollout_budget=max_rollout_budget,
            safety_invariants=tuple(safety_invariants or ("zero_unauthorized_actions", "no_test_skipping")),
        )
