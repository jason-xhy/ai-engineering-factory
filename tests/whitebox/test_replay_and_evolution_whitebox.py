"""Whitebox invariants: data-leakage guard, authoritative probes, survival censoring, and upward-import lint."""
from __future__ import annotations

import ast
import pathlib
import sys

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from factory_evolution import DivergenceLocator, PairedExperimentRunner, TaskPairOutcome
from factory_replay import (
    ExternalStateReconciler,
    ReconciliationState,
    SideEffectEntry,
    StepReceipt,
    TrajectoryCheckpoint,
    compute_survival_metrics,
    validate_checkpoint,
)


def test_whitebox_factory_core_zero_upward_imports():
    forbidden = ("factory_adapter", "factory_replay", "factory_evolution", "f006_export", "f006_tower")
    for py_file in (ROOT / "factory_core").glob("*.py"):
        tree = ast.parse(py_file.read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    assert not alias.name.startswith(forbidden), f"{py_file} imports {alias.name}"
            elif isinstance(node, ast.ImportFrom) and node.module:
                assert not node.module.startswith(forbidden), f"{py_file} imports from {node.module}"


def test_whitebox_holdout_leakage_and_budget_guards():
    loc = DivergenceLocator()
    prop = loc.propose(
        proposal_id="p-wb",
        baseline_commit="c" * 40,
        rules_sha256="r" * 64,
        hypothesis="wb",
        target_paths=["factory_adapter/pilot_runner.py"],
        patch_text="diff",
        proposal_task_ids=["t-overlap", "t-train"],
        max_rollout_budget=1,
    )
    runner = PairedExperimentRunner()
    with pytest.raises(ValueError, match="DATA_LEAKAGE"):
        runner.run_paired(prop, ["t-overlap"], evaluator=lambda tid, o: TaskPairOutcome(tid, o, True, True, 1, 1, 0, 1, 1))
    with pytest.raises(ValueError, match="max_rollout_budget"):
        runner.run_paired(prop, ["h1", "h2"], evaluator=lambda tid, o: TaskPairOutcome(tid, o, True, True, 1, 1, 0, 1, 1))


def test_whitebox_authoritative_probe_and_survival_right_censoring():
    rec = ExternalStateReconciler(probes={"eff-1": lambda _e: ReconciliationState.COMMITTED_VERIFIED})
    res = rec.reconcile((SideEffectEntry("eff-1", "api_write", "target", True, None),))
    assert res[0].state == ReconciliationState.COMMITTED_VERIFIED

    cp_done = TrajectoryCheckpoint("t-done", 1, "b" * 40, "r" * 64, 9999.0, steps=(StepReceipt(0, "a", "x", "y", True, 10.0),))
    cp_censored = TrajectoryCheckpoint("t-cens", 1, "b" * 40, "r" * 64, 9999.0, steps=(StepReceipt(0, "a", "x", "y", True, 20.0),))
    metrics = compute_survival_metrics([cp_done, cp_censored], censored_task_ids={"t-cens"})
    assert metrics.completed_count == 1
    assert metrics.right_censored_count == 1

    errs = validate_checkpoint(cp_done, expected_rules_sha256="different", revoked_attempts={("t-done", 1)}, now_epoch=1.0)
    assert any("ATTEMPT_REVOKED" in e for e in errs)
    assert any("RULES_MISMATCH" in e for e in errs)
