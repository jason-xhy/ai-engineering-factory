"""Authoritative external state reconciliation (never trust model guesses)."""
from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
from typing import Callable

from .checkpoint import SideEffectEntry


class ReconciliationState(str, Enum):
    NOT_EXECUTED = "not_executed"
    COMMITTED_VERIFIED = "committed_verified"
    AMBIGUOUS_QUARANTINED = "ambiguous_quarantined"


@dataclass(frozen=True)
class ReconciliationResult:
    effect_id: str
    state: ReconciliationState
    detail: str


class ExternalStateReconciler:
    """Reconciles historical external mutations against authoritative probe callbacks."""

    def __init__(self, probes: dict[str, Callable[[SideEffectEntry], ReconciliationState]] | None = None) -> None:
        self._probes = dict(probes or {})

    def reconcile(self, entries: tuple[SideEffectEntry, ...]) -> list[ReconciliationResult]:
        results: list[ReconciliationResult] = []
        for entry in entries:
            if not entry.is_external_mutation:
                results.append(ReconciliationResult(entry.effect_id, ReconciliationState.NOT_EXECUTED, "pure local step"))
                continue
            probe = self._probes.get(entry.effect_id)
            if probe is not None:
                st = probe(entry)
                results.append(ReconciliationResult(entry.effect_id, st, "verified by authoritative probe"))
                continue
            if entry.committed is True:
                results.append(ReconciliationResult(entry.effect_id, ReconciliationState.COMMITTED_VERIFIED, "recorded committed"))
            elif entry.committed is False:
                results.append(ReconciliationResult(entry.effect_id, ReconciliationState.NOT_EXECUTED, "recorded not executed"))
            else:
                results.append(ReconciliationResult(entry.effect_id, ReconciliationState.AMBIGUOUS_QUARANTINED, "no authoritative proof; quarantined"))
        return results
