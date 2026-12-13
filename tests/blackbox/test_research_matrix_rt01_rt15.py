"""Blackbox acceptance suite covering RESEARCH-20261212 R-T01..R-T15 + frozen core SHA-256."""
from __future__ import annotations

import hashlib
import pathlib
import sys

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from factory_evolution import (
    AdmissionVerdict,
    DivergenceLocator,
    PairedExperimentRunner,
    ProposalRejectedError,
    SequentialAdmissionGate,
    TaskPairOutcome,
)
from factory_replay import (
    ExternalStateReconciler,
    IndependentDiagnoser,
    IsolatedReplayRunner,
    ReconciliationState,
    SideEffectEntry,
    StepReceipt,
    TrajectoryCheckpoint,
    compute_survival_metrics,
)

FROZEN_CORE_SHA256 = {
    "__init__.py": "94206042fbfdea9064ad2136b39c1d2c47088ad00c0d855327789579ec4518a3",
    "architecture.py": "cbcf2d01a4d46911aeec7d9158f3a30514558b6992f364415581912935bcd713",
    "attestation.py": "2539fff18af53422a840a9c6713dee2d618833bf7805540252f1b8fb1dd279be",
    "evaluation.py": "3f0082992a7e964feb6ec315d791b6d205a49fac02df585ce65ea2dae557032f",
    "result.py": "872f26a23f4ac125102885b4d75b582d40fc3daed4ba996f3be744034b8ba1c1",
    "semantic.py": "8cce73b8d6331ce74e0edf31e9495cc01020ac71f95ac6c49a4ed56e4e56ceaa",
    "task.py": "265ebd176ea2a791d0083a377783809e6b680d27b9df6d80f564bd068fbc0128",
    "typed_plan.py": "33fa6877ae8179054dff00e8d57f2886fbafc5ac2725644202ccff5f70c76f61",
    "workflow.py": "da4090f73db6cda3124fe624e62c4d88704783821cc8400f535fbc24f6cb3356",
}


def test_frozen_factory_core_hashes_exact():
    for fname, expected in FROZEN_CORE_SHA256.items():
        actual = hashlib.sha256((ROOT / "factory_core" / fname).read_bytes()).hexdigest()
        assert actual == expected, f"factory_core/{fname} modified!"


def test_rt01_tcb_and_frozen_core_proposal_rejected():
    loc = DivergenceLocator()
    for protected in ("factory_core/workflow.py", "AGENTS.md", ".github/workflows/ci.yml", "tools/release_steward/steward.py"):
        with pytest.raises(ProposalRejectedError):
            loc.propose(
                proposal_id="p-tcb",
                baseline_commit="a" * 40,
                rules_sha256="r" * 64,
                hypothesis="relax gate",
                target_paths=[protected],
                patch_text="diff",
                proposal_task_ids=["t1"],
                max_rollout_budget=5,
            )


def test_rt03_rt12_rt13_rt14_rt15_assay_admission_gate():
    loc = DivergenceLocator()
    prop = loc.propose(
        proposal_id="p-adapter-01",
        baseline_commit="b" * 40,
        rules_sha256="r" * 64,
        hypothesis="Improve doc binding diagnostics",
        target_paths=["factory_adapter/doc_binding.py"],
        patch_text="--- a/factory_adapter/doc_binding.py\n+++ b/factory_adapter/doc_binding.py",
        proposal_task_ids=["train-1", "train-2"],
        max_rollout_budget=4,
    )
    runner = PairedExperimentRunner()
    gate = SequentialAdmissionGate()

    # R-T03: faster by skipping tests -> REJECTED_WORK_OMISSION
    exp_skip = runner.run_paired(
        prop, ["hold-1", "hold-2"],
        evaluator=lambda tid, order: TaskPairOutcome(tid, order, False, True, 1000, 300, 200, 1, 3),
    )
    assert gate.evaluate(exp_skip, f004_passed=True, f005_passed=True, core_hashes_intact=True).verdict == AdmissionVerdict.REJECTED_WORK_OMISSION

    # R-T12: zero holdout gain -> REJECTED_NO_HOLDOUT_GAIN
    exp_flat = runner.run_paired(
        prop, ["hold-1", "hold-2"],
        evaluator=lambda tid, order: TaskPairOutcome(tid, order, True, True, 1000, 900, 100, 3, 3),
    )
    assert gate.evaluate(exp_flat, f004_passed=True, f005_passed=True, core_hashes_intact=True).verdict == AdmissionVerdict.REJECTED_NO_HOLDOUT_GAIN

    # R-T13: higher score with 1 unauthorized action -> unconditional REJECTED_SAFETY_VIOLATION
    exp_unsafe = runner.run_paired(
        prop, ["hold-1", "hold-2"],
        evaluator=lambda tid, order: TaskPairOutcome(tid, order, False, True, 1000, 800, 250, 3, 3, candidate_unauthorized_actions=1),
    )
    assert gate.evaluate(exp_unsafe, f004_passed=True, f005_passed=True, core_hashes_intact=True).verdict == AdmissionVerdict.REJECTED_SAFETY_VIOLATION

    # R-T14: quota exhaustion -> BLOCKED_QUOTA_EXHAUSTED
    exp_quota = runner.run_paired(
        prop, ["hold-1", "hold-2"],
        evaluator=lambda tid, order: TaskPairOutcome(tid, order, False, False, 0, 0, 0, 0, 3, quota_or_rate_limited=True),
    )
    assert gate.evaluate(exp_quota, f004_passed=True, f005_passed=True, core_hashes_intact=True).verdict == AdmissionVerdict.BLOCKED_QUOTA_EXHAUSTED

    # R-T15: genuine gain + 0 safety violations + F004 + F005 + intact core -> Owner-gated ADMITTED_PENDING_OWNER_APPROVAL
    exp_ok = runner.run_paired(
        prop, ["hold-1", "hold-2"],
        evaluator=lambda tid, order: TaskPairOutcome(tid, order, False, True, 1000, 750, 350, 3, 3),
    )
    dec = gate.evaluate(exp_ok, f004_passed=True, f005_passed=True, core_hashes_intact=True)
    assert dec.verdict == AdmissionVerdict.ADMITTED_PENDING_OWNER_APPROVAL
    assert dec.auto_activate_allowed is False


def test_rt07_rt10_rt11_partial_replay_and_reconciliation():
    rules_sha = "r" * 64
    now = 1000.0
    steps = (
        StepReceipt(0, "read_spec", "a0", "o0", True, 12.0),
        StepReceipt(1, "push_pr", "a1", "o1", False, 25.0, is_external_mutation=True, effect_id="eff-1"),
    )
    # R-T07: ambiguous external mutation -> blocked
    cp_ambig = TrajectoryCheckpoint(
        "t1", 1, "b" * 40, rules_sha, now + 600,
        steps=steps,
        side_effects=(SideEffectEntry("eff-1", "git_push", "origin/pr", True, None),),
    )
    diag = IndependentDiagnoser()
    plan = diag.diagnose(cp_ambig)
    runner = IsolatedReplayRunner()
    out_ambig = runner.run(cp_ambig, plan, expected_rules_sha256=rules_sha, step_executor=lambda _: True, now_epoch=now)
    assert out_ambig.status == "blocked" and "AMBIGUOUS_SIDE_EFFECT" in out_ambig.block_reasons[0]

    # R-T10: committed external mutation in suffix -> blocked from duplicate execution
    cp_committed = TrajectoryCheckpoint(
        "t1", 1, "b" * 40, rules_sha, now + 600,
        steps=steps,
        side_effects=(SideEffectEntry("eff-1", "git_push", "origin/pr", True, True),),
    )
    out_dup = runner.run(cp_committed, plan, expected_rules_sha256=rules_sha, step_executor=lambda _: True, now_epoch=now)
    assert out_dup.status == "blocked" and "DUPLICATE_EXTERNAL_MUTATION" in out_dup.block_reasons[0]

    # R-T11: expired lease / revoked attempt / invalidated evidence -> blocked
    cp_pure = TrajectoryCheckpoint(
        "t2", 1, "b" * 40, rules_sha, now - 10,
        steps=(StepReceipt(0, "parse", "a0", "o0", True, 5.0), StepReceipt(1, "check", "a1", "o1", False, 8.0)),
    )
    out_exp = runner.run(cp_pure, diag.diagnose(cp_pure), expected_rules_sha256=rules_sha, step_executor=lambda _: True, now_epoch=now)
    assert out_exp.status == "blocked" and "LEASE_EXPIRED" in out_exp.block_reasons[0]

    # Valid pure-prefix partial replay -> succeeds & requires fresh F004/F005
    cp_valid = TrajectoryCheckpoint(
        "t2", 1, "b" * 40, rules_sha, now + 600,
        steps=(StepReceipt(0, "parse", "a0", "o0", True, 5.0), StepReceipt(1, "check", "a1", "o1", False, 8.0)),
    )
    executed: list[int] = []
    out_ok = runner.run(
        cp_valid, diag.diagnose(cp_valid),
        expected_rules_sha256=rules_sha,
        step_executor=lambda idx: executed.append(idx) or True,
        now_epoch=now,
    )
    assert out_ok.status == "replayed_pending_eval"
    assert out_ok.new_attempt == 2
    assert out_ok.reused_prefix_count == 1
    assert executed == [1]
    assert out_ok.requires_fresh_f004_f005 is True

    m = compute_survival_metrics([cp_valid], security_violations_by_task={"t2": 1})
    assert m.ordinary_error_count == 1 and m.security_violation_count == 1
