"""Immutable trajectory checkpoints, lease fencing, and revocation guards."""
from __future__ import annotations

import hashlib
import json
import time
from dataclasses import dataclass, field
from typing import Any


@dataclass(frozen=True)
class StepReceipt:
    """Cryptographically digest-bound record of one execution step."""

    step_index: int
    tool_name: str
    args_digest: str
    output_digest: str
    succeeded: bool
    duration_ms: float
    is_external_mutation: bool = False
    effect_id: str | None = None

    def digest(self) -> str:
        raw = json.dumps(
            {
                "step_index": self.step_index,
                "tool_name": self.tool_name,
                "args_digest": self.args_digest,
                "output_digest": self.output_digest,
                "succeeded": self.succeeded,
                "is_external_mutation": self.is_external_mutation,
                "effect_id": self.effect_id,
            },
            sort_keys=True,
            separators=(",", ":"),
        ).encode("utf-8")
        return hashlib.sha256(raw).hexdigest()


@dataclass(frozen=True)
class SideEffectEntry:
    """Explicit external side-effect ledger entry required before any replay."""

    effect_id: str
    operation: str
    target: str
    is_external_mutation: bool
    committed: bool | None  # True=committed, False=never ran, None=ambiguous/unknown


@dataclass(frozen=True)
class TrajectoryCheckpoint:
    """Fenced checkpoint bound to task, attempt, git base, rules hash, and lease."""

    task_id: str
    attempt: int
    base_sha: str
    rules_sha256: str
    lease_until_epoch: float
    revoked: bool = False
    evidence_invalidated: bool = False
    steps: tuple[StepReceipt, ...] = field(default_factory=tuple)
    side_effects: tuple[SideEffectEntry, ...] = field(default_factory=tuple)


def validate_checkpoint(
    cp: TrajectoryCheckpoint,
    *,
    expected_rules_sha256: str,
    revoked_attempts: set[tuple[str, int]] | None = None,
    now_epoch: float | None = None,
) -> list[str]:
    """Fail-closed validation enforcing R-T11 (expiry, revocation, rule drift)."""
    errors: list[str] = []
    now = time.time() if now_epoch is None else float(now_epoch)
    if cp.revoked:
        errors.append("BLOCK[CHECKPOINT_REVOKED]: checkpoint marked revoked")
    if revoked_attempts and (cp.task_id, cp.attempt) in revoked_attempts:
        errors.append(f"BLOCK[ATTEMPT_REVOKED]: ({cp.task_id}, attempt={cp.attempt}) was revoked")
    if cp.evidence_invalidated:
        errors.append("BLOCK[EVIDENCE_INVALIDATED]: upstream evidence was invalidated")
    if cp.lease_until_epoch <= now:
        errors.append("BLOCK[LEASE_EXPIRED]: checkpoint lease expired; re-verify from clean state")
    if cp.rules_sha256 != expected_rules_sha256:
        errors.append("BLOCK[RULES_MISMATCH]: checkpoint rules_sha256 differs from active rules")
    indices = [s.step_index for s in cp.steps]
    if indices != list(range(len(indices))):
        errors.append("BLOCK[NON_CONTIGUOUS_STEPS]: checkpoint step indices are not contiguous from 0")
    return errors
