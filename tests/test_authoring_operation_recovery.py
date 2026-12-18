"""Test exact prepaid operation recovery without resetting authority or native costs."""

import json
from datetime import UTC, datetime

import pytest
from PIL import Image

from codex_blender_modeler.authoring_policy import operation_recovery as recovery
from codex_blender_modeler.authoring_policy import service
from codex_blender_modeler.authoring_policy.models import AuthoringCostV01
from codex_blender_modeler.orchestration.models import (
    WorkflowAttempt,
    WorkflowPlan,
    WorkflowRequest,
)
from codex_blender_modeler.orchestration.service import plan_workflow


@pytest.fixture
def bound(tmp_path, monkeypatch):
    """Create a genuine planned Standard binding without executing Blender."""
    monkeypatch.setattr(service, "source_digest", lambda: "a" * 64)
    monkeypatch.setenv("CBM_WORKSPACE_ROOT", str(tmp_path / "jobs"))
    reference = tmp_path / "reference.png"
    Image.new("RGB", (32, 32), "gray").save(reference)
    state = plan_workflow(
        "Create a fresh rock for the recovery test",
        job_id="recovery_asset",
        reference_path=reference,
    )
    root = tmp_path / "jobs/recovery_asset"
    wr = root / "workflows" / state.workflow_id
    plan = WorkflowPlan.model_validate_json((wr / "plan.json").read_bytes())
    request = WorkflowRequest.model_validate_json((wr / "request.json").read_bytes())
    decision = service.decisions(root, service.load_mandate(root))[0]
    return root, wr, plan, request, decision


def attempt(bound, ordinal, *, status="failed", fingerprint="b" * 64):
    """Publish one exact fixture native attempt at its real workflow-owned path."""
    root, wr, _, _, _ = bound
    value = WorkflowAttempt(
        attempt_id=f"attempt-{ordinal:04d}-fixture",
        workflow_id=wr.name,
        job_id=root.name,
        step_id="qa.run",
        plan_sha256=service.sha256_file(wr / "plan.json"),
        input_fingerprint=fingerprint,
        status=status,
        started_at=datetime.now(UTC),
        completed_at=None if status == "running" else datetime.now(UTC),
        output_fingerprint="c" * 64 if status == "succeeded" else None,
        error_type="RuntimeError" if status == "failed" else None,
        error_message="fixture native failure" if status == "failed" else None,
    )
    path = wr / "attempts/qa.run" / f"{value.attempt_id}.json"
    service.publish(path, value)
    return path


def retry(bound):
    """Reserve the single same-input retry after its original failed attempt."""
    root, wr, _, _, _ = bound
    attempt(bound, 1)
    cost = AuthoringCostV01(qa_sets=1, qa_evaluations=1, native_calls=1)
    target = recovery.retry_target(
        wr.name, "qa.run", "b" * 64, service.sha256_file(wr / "plan.json")
    )
    decision = service.reserve(
        root,
        operation_id=f"{wr.name}.qa.run.retry1",
        action="technical_retry",
        target_sha256=target,
        current_source_sha256="b" * 64,
        reason="One exact native retry",
        cost=cost,
    )
    return decision, cost


def test_base_reservation_crash_recovers_without_new_cost(bound):
    """Adopt the existing orphan only when its missing binding has no execution."""
    root, wr, plan, request, decision = bound
    (wr / "authoring_binding.json").unlink()
    before = service.usage(service.decisions(root, service.load_mandate(root)))
    recovered = recovery.recover_workflow_reservation(
        root, wr, plan, request, action=decision.action, cost=decision.cost
    )
    assert recovered == decision
    assert not (wr / "authoring_binding.json").exists()
    assert service.usage(service.decisions(root, service.load_mandate(root))) == before
    with pytest.raises(service.AuthoringBoundaryError, match="already reserved"):
        service.reserve(
            root,
            operation_id=decision.operation_id,
            action=decision.action,
            target_sha256=decision.target_sha256,
            current_source_sha256=decision.current_source_sha256,
            reason=decision.reason,
            cost=decision.cost,
        )


def test_base_recovery_cannot_adopt_conflicting_native_work(bound):
    """Missing authority publication never retroactively authorizes an existing attempt."""
    root, wr, plan, request, decision = bound
    (wr / "authoring_binding.json").unlink()
    attempt(bound, 1)
    with pytest.raises(service.AuthoringBoundaryError, match="attempt"):
        recovery.recover_workflow_reservation(
            root, wr, plan, request, action=decision.action, cost=decision.cost
        )


def test_missing_binding_publication_is_exact_and_idempotent(bound):
    """Reconcile a base publication crash without a new mandate, reservation or execution."""
    root, wr, _, _, decision = bound
    path = wr / "authoring_binding.json"
    original = path.read_bytes()
    mandate_bytes = (root / "authoring_policy/mandate.json").read_bytes()
    path.unlink()
    assert recovery.recover_missing_workflow_binding(root, wr)
    assert path.read_bytes() == original
    assert not recovery.recover_missing_workflow_binding(root, wr)
    assert (root / "authoring_policy/mandate.json").read_bytes() == mandate_bytes
    assert service.decisions(root, service.load_mandate(root)) == [decision]


def test_public_reconcile_recovers_orphan_binding_without_execution(bound, monkeypatch):
    """The public locked reconcile path adopts only prepaid authority and runs no host tool."""
    from codex_blender_modeler.orchestration import service as orchestration

    def forbidden_host(*args, **kwargs):
        """Fail the fixture if reconciliation attempts any native execution."""
        raise AssertionError("reconcile must not execute a host tool")

    monkeypatch.setattr(orchestration, "_execute_host_tool", forbidden_host)
    root, wr, _, _, decision = bound
    path = wr / "authoring_binding.json"
    original = path.read_bytes()
    mandate = (root / "authoring_policy/mandate.json").read_bytes()
    before = service.usage(service.decisions(root, service.load_mandate(root)))
    path.unlink()
    first = orchestration.reconcile_workflow(root.name, wr.name)
    second = orchestration.reconcile_workflow(root.name, wr.name)
    assert first.workflow_id == second.workflow_id == wr.name
    assert path.read_bytes() == original
    assert (root / "authoring_policy/mandate.json").read_bytes() == mandate
    assert service.decisions(root, service.load_mandate(root)) == [decision]
    assert service.usage(service.decisions(root, service.load_mandate(root))) == before
    assert not list((wr / "attempts").glob("**/*.json"))


def test_public_resume_pre_attempt_guard_rejection_does_not_invent_attempt(bound, monkeypatch):
    """A policy preflight block publishes no attempt and preserves paid-operation counters."""
    from codex_blender_modeler.authoring_policy import workflow as policy_workflow
    from codex_blender_modeler.orchestration import service as orchestration

    def reject_before_attempt(*args, **kwargs):
        """Simulate an exact authority guard blocking before native execution starts."""
        raise service.AuthoringBoundaryError("fixture policy boundary before attempt")

    def forbidden_host(*args, **kwargs):
        """Fail if a rejected policy check reaches native execution."""
        raise AssertionError("policy rejection must not execute a host tool")

    monkeypatch.setattr(policy_workflow, "guard_host_step", reject_before_attempt)
    monkeypatch.setattr(orchestration, "_execute_host_tool", forbidden_host)
    root, wr, _, _, decision = bound
    before = service.usage(service.decisions(root, service.load_mandate(root)))
    state = orchestration.resume_workflow(root.name, wr.name, max_host_steps=1)
    current = next(item for item in state.steps if item.step_id == state.current_step_id)
    assert state.status == current.status == "blocked"
    assert current.attempt_count == 0
    assert not list((wr / "attempts").glob("**/*.json"))
    assert service.decisions(root, service.load_mandate(root)) == [decision]
    assert service.usage(service.decisions(root, service.load_mandate(root))) == before


def test_missing_binding_does_not_mint_authority_or_adopt_native_attempt(bound, tmp_path):
    """Absence remains legacy; an unbound native attempt cannot gain retrospective authority."""
    foreign = tmp_path / "legacy"
    wr = foreign / "workflows/wf-20261106t100000z-12345678"
    wr.mkdir(parents=True)
    assert not recovery.recover_missing_workflow_binding(foreign, wr)
    assert not (foreign / "authoring_policy").exists()
    root, wr, _, _, _ = bound
    (wr / "authoring_binding.json").unlink()
    attempt(bound, 1)
    with pytest.raises(service.AuthoringBoundaryError, match="attempt"):
        recovery.recover_missing_workflow_binding(root, wr)
    assert not (wr / "authoring_binding.json").exists()


@pytest.mark.parametrize("change", ["action", "cost", "source", "target", "switch"])
def test_exact_recovery_rejects_changed_authority(bound, change):
    """A familiar operation ID never authorizes altered work or fresh budget."""
    root, _, _, _, decision = bound
    kwargs = dict(
        operation_id=decision.operation_id,
        action=decision.action,
        target_sha256=decision.target_sha256,
        current_source_sha256=decision.current_source_sha256,
        cost=decision.cost,
        strategy_switch=decision.strategy_switch,
    )
    edits = {
        "action": ("action", "qa"),
        "cost": ("cost", AuthoringCostV01()),
        "source": ("current_source_sha256", "d" * 64),
        "target": ("target_sha256", "d" * 64),
        "switch": ("strategy_switch", True),
    }
    key, value = edits[change]
    kwargs[key] = value
    with pytest.raises(service.AuthoringBoundaryError, match="different"):
        recovery.exact_reservation(root, **kwargs)


def test_current_prepaid_operation_valid_at_capacity_but_closed_not_executable(bound):
    """A reserved final slot remains executable; completion blocks replay."""
    root, wr, _, _, decision = bound
    assert (
        service.usage([decision])["initial_versions"]
        == service.load_mandate(root).limits.initial_versions
    )
    assert recovery.validate_current_operation(root, wr) == decision
    service.close(root, decision, outcome="succeeded", result_sha256="d" * 64)
    with pytest.raises(service.AuthoringBoundaryError, match="closed"):
        recovery.validate_current_operation(root, wr)


def test_retry_reserved_before_attempt_is_adopted_once(bound):
    """Recover the exact pre-attempt crash without consuming a second technical retry."""
    root, wr, _, _, _ = bound
    decision, cost = retry(bound)
    assert recovery.recover_retry_reservation(root, wr, "qa.run", "b" * 64, 1, cost) == decision
    assert (
        service.usage(service.decisions(root, service.load_mandate(root)))["technical_retries"] == 1
    )
    attempt(bound, 2, status="running")
    with pytest.raises(service.AuthoringBoundaryError, match="attempt"):
        recovery.recover_retry_reservation(root, wr, "qa.run", "b" * 64, 1, cost)


@pytest.mark.parametrize("status", ["succeeded", "failed"])
def test_retry_terminal_receipt_closes_idempotently(bound, status):
    """Close success or failure against the exact attempt while retaining all charges."""
    root, _, _, _, _ = bound
    decision, _ = retry(bound)
    path = attempt(bound, 2, status=status)
    first = recovery.close_retry_reservation(root, decision, outcome=status, attempt_path=path)
    second = recovery.close_retry_reservation(root, decision, outcome=status, attempt_path=path)
    assert first == second
    assert first.result_sha256 == service.sha256_file(path)
    assert (
        service.usage(service.decisions(root, service.load_mandate(root)))["technical_retries"] == 1
    )


def test_retry_reconcile_does_not_execute_and_ignores_original_failed_attempt(bound):
    """A saved successful retry is closed after a crash; its original failure is not substituted."""
    root, wr, _, _, _ = bound
    decision, _ = retry(bound)
    assert recovery.reconcile_retry_reservations(root, wr) == []
    path = attempt(bound, 2, status="succeeded")
    assert recovery.reconcile_retry_reservations(root, wr) == [decision.operation_id]
    result = json.loads(
        (root / f"authoring_policy/results/{decision.sequence:04d}.json").read_bytes()
    )
    assert result["result_sha256"] == service.sha256_file(path)
    assert recovery.reconcile_retry_reservations(root, wr) == []


def test_retry_receipt_rejects_other_input_and_ordinal(bound):
    """Prevent receipt mixing between the original attempt, retry and another source."""
    root, wr, _, _, _ = bound
    decision, _ = retry(bound)
    old = next((wr / "attempts/qa.run").glob("*.json"))
    with pytest.raises(service.AuthoringBoundaryError):
        recovery.close_retry_reservation(root, decision, outcome="failed", attempt_path=old)
    wrong = attempt(bound, 2, status="succeeded", fingerprint="e" * 64)
    with pytest.raises(service.AuthoringBoundaryError):
        recovery.close_retry_reservation(root, decision, outcome="succeeded", attempt_path=wrong)


def test_current_operation_rejects_changed_source_and_missing_mandate(bound, monkeypatch):
    """Recovery never creates authority for an old-source or unbound historical workflow."""
    root, wr, _, _, _ = bound
    monkeypatch.setattr(service, "source_digest", lambda: "f" * 64)
    with pytest.raises(service.AuthoringBoundaryError, match="source"):
        recovery.validate_current_operation(root, wr)
    monkeypatch.setattr(service, "source_digest", lambda: "a" * 64)
    (root / "authoring_policy/mandate.json").unlink()
    with pytest.raises(service.AuthoringBoundaryError, match="mandate"):
        recovery.validate_current_operation(root, wr)


def test_running_retry_is_preserved_without_synthetic_completion(bound):
    """Unknown running native work is left for existing recovery instead of guessed completion."""
    root, wr, _, _, _ = bound
    decision, _ = retry(bound)
    path = attempt(bound, 2, status="running")
    original = path.read_bytes()
    assert recovery.reconcile_retry_reservations(root, wr) == []
    assert path.read_bytes() == original
    assert not (root / f"authoring_policy/results/{decision.sequence:04d}.json").exists()


def test_workflow_recovery_rejects_changed_binding_and_foreign_paths(bound, tmp_path):
    """Do not recover authority through a mixed binding or path outside the owned job."""
    root, wr, _, _, _ = bound
    with pytest.raises(service.AuthoringBoundaryError, match="escapes"):
        recovery.validate_current_operation(root, tmp_path / "foreign")
    path = wr / "authoring_binding.json"
    value = json.loads(path.read_bytes())
    value["plan_sha256"] = "f" * 64
    path.write_text(json.dumps(value), encoding="utf-8")
    with pytest.raises(service.AuthoringBoundaryError, match="binding"):
        recovery.validate_current_operation(root, wr)


def test_retry_recovery_rejects_ambiguous_attempt_ordinal(bound):
    """Two files claiming one retry cannot be selected by filename order."""
    root, wr, _, _, _ = bound
    retry(bound)
    path = attempt(bound, 2, status="succeeded")
    value = json.loads(path.read_bytes())
    value["attempt_id"] = "attempt-0002-second"
    service.publish(path.parent / "attempt-0002-second.json", value)
    with pytest.raises(service.AuthoringBoundaryError, match="multiple"):
        recovery.reconcile_retry_reservations(root, wr)


def _unreserve_fixture(bound):
    """Simulate an interrupted fixture plan before its first reservation, preserving inputs."""
    root, wr, _, _, decision = bound
    for path in (
        wr / "authoring_binding.json", wr / "state.json",
        root / f"authoring_policy/decisions/{decision.sequence:04d}.json",
    ):
        path.unlink()
    return {name: (wr / name).read_bytes() for name in ("request.json", "plan.json")}


@pytest.mark.parametrize("entrypoint", ["reconcile_workflow", "resume_workflow"])
def test_unreserved_plan_without_companion_stops_before_state_or_native(
    bound, monkeypatch, entrypoint
):
    """An improvement-first partial plan must not fall through as an unpriced legacy run."""
    from codex_blender_modeler.orchestration import service as orchestration

    root, wr, _, _, _ = bound
    original = _unreserve_fixture(bound)

    def forbidden_host(*args, **kwargs):
        """Assert that the public recovery guard precedes every native tool."""
        raise AssertionError("unreserved plan reached native execution")

    monkeypatch.setattr(orchestration, "_execute_host_tool", forbidden_host)
    with pytest.raises(service.AuthoringBoundaryError):
        getattr(orchestration, entrypoint)(root.name, wr.name)
    assert not (wr / "state.json").exists()
    assert not (wr / "authoring_binding.json").exists()
    assert not list((wr / "attempts").glob("**/*.json"))
    assert not service.decisions(root, service.load_mandate(root))
    assert original == {name: (wr / name).read_bytes() for name in original}


@pytest.mark.parametrize(
    "failpoint", ["before_reservation", "after_reservation", "after_binding", None]
)
def test_proved_partial_plan_recovery_prices_once_across_publication_failpoints(
    bound, monkeypatch, failpoint
):
    """A tested admission seam still uses the real paid binding and uncertain-outcome recovery."""
    from codex_blender_modeler.authoring_policy import prebinding_source_successor as successor
    from codex_blender_modeler.orchestration import service as orchestration

    root, wr, _, _, original_decision = bound
    original = _unreserve_fixture(bound)
    admissions = []

    def validated_admission(checked_root, checked_workflow, **kwargs):
        """Isolate companion semantics while exercising actual reservation and state writers."""
        assert (checked_root, checked_workflow) == (root, wr)
        admissions.append(True)

    def forbidden_host(*args, **kwargs):
        """Reconcile never executes a native tool, even after complete authority publication."""
        raise AssertionError("reconcile reached native execution")

    monkeypatch.setattr(successor, "validate_prebinding_recovery", validated_admission)
    monkeypatch.setattr(orchestration, "_execute_host_tool", forbidden_host)
    real_publish = service.publish
    interrupted = False

    def interrupted_publish(path, value):
        """Emulate one uncertain successful publication without modifying immutable payloads."""
        nonlocal interrupted
        match = (
            (
                failpoint in {"before_reservation", "after_reservation"}
                and path.parent.name == "decisions"
            )
            or (failpoint == "after_binding" and path.name == "authoring_binding.json")
        )
        if match and not interrupted:
            interrupted = True
            if failpoint != "before_reservation":
                real_publish(path, value)
            raise RuntimeError("fixture interrupted publication")
        return real_publish(path, value)

    from codex_blender_modeler.authoring_policy import workflow as policy_workflow

    monkeypatch.setattr(service, "publish", interrupted_publish)
    monkeypatch.setattr(policy_workflow, "publish", interrupted_publish)
    if failpoint is not None:
        with pytest.raises(RuntimeError, match="interrupted publication"):
            orchestration.reconcile_workflow(root.name, wr.name)
        assert not (wr / "state.json").exists()
    orchestration.reconcile_workflow(root.name, wr.name)
    orchestration.reconcile_workflow(root.name, wr.name)
    paid = service.decisions(root, service.load_mandate(root))
    assert len(paid) == 1
    assert paid[0].operation_id == wr.name
    assert paid[0].cost == original_decision.cost
    assert len(admissions) == (2 if failpoint == "before_reservation" else 1)
    assert original == {name: (wr / name).read_bytes() for name in original}
    assert not list((wr / "attempts").glob("**/*.json"))
