"""Recover exact prepaid Standard operations without minting or refunding authority."""

from __future__ import annotations

import json
from pathlib import Path

from ..blender_artifacts import stable_json_digest
from ..orchestration.locks import _lock_transition_guard
from ..orchestration.models import WorkflowAttempt, WorkflowPlan, WorkflowRequest
from . import service
from .models import AuthoringCostV01, AuthoringOperationResultV01, AuthoringPolicyDecisionV01


def _owned_path(root: Path, path: Path) -> Path:
    """Reject foreign and linked paths before reading any recovery evidence."""
    try:
        relative = path.absolute().relative_to(root.resolve()).as_posix()
    except ValueError as exc:
        raise service.AuthoringBoundaryError("operation evidence escapes its job") from exc
    return service.contained(root, relative)


def _workflow(root: Path, workflow_root: Path):
    """Read exact owned bytes and reject recovery outside an explicit continuation scope."""
    wr = _owned_path(root, workflow_root)
    relative = wr.relative_to(root.resolve()).as_posix()
    if wr.parent != root.resolve() / "workflows":
        raise service.AuthoringBoundaryError("operation is outside the workflow directory")
    mandate = service.load_mandate(root)
    if mandate is None:
        raise service.AuthoringBoundaryError("operation recovery requires an existing mandate")
    plan_path = service.contained(root, f"{relative}/plan.json")
    request_path = service.contained(root, f"{relative}/request.json")
    plan = WorkflowPlan.model_validate_json(plan_path.read_bytes())
    request = WorkflowRequest.model_validate_json(request_path.read_bytes())
    from .continuation import guard_existing_workflow

    guard_existing_workflow(root, request, plan)
    if (
        plan.workflow_id != wr.name
        or request.workflow_id != wr.name
        or plan.job_id != root.name
        or request.job_id != root.name
        or plan.request_sha256 != service.sha256_file(request_path)
        or request.execution_policy != "standard"
        or request.delivery_scope != "preview_only"
        or request.primary_reference is None
        or request.primary_reference.path != mandate.reference.path
        or request.primary_reference.sha256 != mandate.reference.sha256
    ):
        raise service.AuthoringBoundaryError("workflow recovery scope or request binding changed")
    return wr, plan, request, mandate


def _recorded_result(root: Path, decision: AuthoringPolicyDecisionV01):
    """Validate an existing result before treating a reservation as closed."""
    path = service.contained(root, f"authoring_policy/results/{decision.sequence:04d}.json")
    if not path.exists():
        return None
    result = AuthoringOperationResultV01.model_validate_json(path.read_bytes())
    source = service.contained(root, f"authoring_policy/decisions/{decision.sequence:04d}.json")
    if result.decision_sha256 != service.sha256_file(source):
        raise service.AuthoringBoundaryError("operation result belongs to a different decision")
    return result


def exact_reservation(
    root: Path,
    *,
    operation_id: str,
    action: str,
    target_sha256: str,
    current_source_sha256: str,
    cost: AuthoringCostV01,
    strategy_switch: bool = False,
) -> AuthoringPolicyDecisionV01 | None:
    """Locate an open exact reservation; absence never creates or replaces authority."""
    mandate = service.load_mandate(root)
    if mandate is None:
        raise service.AuthoringBoundaryError("operation recovery requires an existing mandate")
    decision = next(
        (item for item in service.decisions(root, mandate) if item.operation_id == operation_id),
        None,
    )
    if decision is None:
        return None
    if (
        decision.action != action
        or decision.target_sha256 != target_sha256
        or decision.current_source_sha256 != current_source_sha256
        or decision.cost != cost
        or decision.strategy_switch != strategy_switch
    ):
        raise service.AuthoringBoundaryError("existing reservation authorizes different work")
    if _recorded_result(root, decision) is not None:
        raise service.AuthoringBoundaryError("operation reservation is already closed")
    return decision


def validate_current_operation(
    root: Path,
    workflow_root: Path,
    *,
    require_pending: bool = True,
) -> AuthoringPolicyDecisionV01:
    """Validate prepaid work without applying a future-operation capacity check."""
    wr, _, _, mandate = _workflow(root, workflow_root)
    binding_path = service.contained(root, f"workflows/{wr.name}/authoring_binding.json")
    value = json.loads(binding_path.read_bytes())
    decision = next(
        (item for item in service.decisions(root, mandate) if item.operation_id == wr.name), None
    )
    if decision is None:
        raise service.AuthoringBoundaryError("workflow has no existing reservation")
    reservation_path = f"authoring_policy/decisions/{decision.sequence:04d}.json"
    if (
        value.get("schema_version") != "0.1.0"
        or value.get("human_approval") is not False
        or value.get("mandate_sha256")
        != service.sha256_file(root / "authoring_policy/mandate.json")
        or value.get("plan_sha256") != service.sha256_file(wr / "plan.json")
        or decision.target_sha256 != value.get("plan_sha256")
        or value.get("reservation") != reservation_path
        or value.get("reservation_sha256")
        != service.sha256_file(service.contained(root, reservation_path))
    ):
        raise service.AuthoringBoundaryError("current operation binding changed")
    result = _recorded_result(root, decision)
    if require_pending and result is not None:
        raise service.AuthoringBoundaryError("current operation is already closed")
    return decision


def recover_workflow_reservation(
    root: Path,
    workflow_root: Path,
    plan,
    request,
    *,
    action: str,
    cost: AuthoringCostV01,
    strategy_switch: bool = False,
) -> AuthoringPolicyDecisionV01 | None:
    """Adopt only a pre-execution reservation interrupted before binding publication."""
    wr, saved_plan, saved_request, _ = _workflow(root, workflow_root)
    if saved_plan != plan or saved_request != request:
        raise service.AuthoringBoundaryError("workflow recovery supplied different plan or request")
    current_scene = service.contained(root, "analysis/scene_spec.json")
    current_source = (
        service.sha256_file(current_scene)
        if current_scene.is_file()
        else request.primary_reference.sha256
    )
    if (wr / "authoring_binding.json").exists():
        decision = validate_current_operation(root, wr)
        # Canonical inputs may legitimately advance inside an already-bound workflow.
        current_source = decision.current_source_sha256
    decision = exact_reservation(
        root,
        operation_id=wr.name,
        action=action,
        target_sha256=service.sha256_file(wr / "plan.json"),
        current_source_sha256=current_source,
        cost=cost,
        strategy_switch=strategy_switch,
    )
    if decision is None:
        return None
    if not (wr / "authoring_binding.json").exists() and any((wr / "attempts").glob("**/*.json")):
        raise service.AuthoringBoundaryError("unbound reservation has conflicting native attempts")
    return decision


def recover_missing_workflow_binding(root: Path, workflow_root: Path) -> bool:
    """Recover exact paid bindings or an explicitly proved unreserved plan under the lock."""
    wr = _owned_path(root, workflow_root)
    binding_path = service.contained(root, f"workflows/{wr.name}/authoring_binding.json")
    mandate = service.load_mandate(root)
    if mandate is None:
        if binding_path.exists() or any((root / "authoring_policy/decisions").glob("*.json")):
            raise service.AuthoringBoundaryError("orphan operation has no existing mandate")
        return False
    if binding_path.exists():
        validate_current_operation(root, wr, require_pending=False)
        return False
    recorded = next(
        (item for item in service.decisions(root, mandate) if item.operation_id == wr.name), None
    )
    if recorded is None:
        request = WorkflowRequest.model_validate_json((wr / "request.json").read_bytes())
        explicit_authoring = any(
            getattr(request, name) is not None
            for name in (
                "authoring_revision_intent", "authoring_continuation",
                "authoring_supplement", "authoring_detail_epoch",
            )
        )
        if not explicit_authoring and (wr / "state.json").exists():
            # Existing unbound legacy state does not inherit newly introduced authority.
            return False
        return recover_unreserved_workflow_plan(root, wr)
    wr, plan, request, _ = _workflow(root, wr)
    from .revision_intent import intent_action, operation_routing_enabled, validate_revision_intent
    from .workflow import HOST_COSTS

    costs = {name: 0 for name in AuthoringCostV01.model_fields}
    for step in plan.steps:
        if step.execution_mode != "host":
            continue
        if step.tool_name not in HOST_COSTS:
            raise service.AuthoringBoundaryError("orphan workflow contains an unpriced native tool")
        for name, count in HOST_COSTS[step.tool_name].items():
            costs[name] += count
    intent = validate_revision_intent(root, request)
    corrected = plan.intent == "new_asset" or intent is not None or operation_routing_enabled(root)
    if plan.intent == "new_asset":
        if (
            request.raw_request != mandate.request
            or recorded.action != "author_initial"
            or recorded.strategy_switch
        ):
            raise service.AuthoringBoundaryError("orphan initial request differs from its mandate")
    elif corrected and plan.intent in {"revise_asset", "material_authoring"}:
        if intent is None:
            raise service.AuthoringBoundaryError(
                "orphan correction requires its existing exact intent"
            )
        counter = (
            "structural_revisions" if intent.purpose == "structural" else "local_material_revisions"
        )
        action, switching = intent_action(
            intent,
            plan,
            {
                "route": counter,
                "defect": intent.defect,
                "strategy_switch": recorded.strategy_switch,
            },
        )
        if action != recorded.action or switching != recorded.strategy_switch:
            raise service.AuthoringBoundaryError(
                "orphan correction differs from its reserved intent"
            )
    decision = recover_workflow_reservation(
        root,
        wr,
        plan,
        request,
        action=recorded.action,
        cost=AuthoringCostV01(**costs),
        strategy_switch=recorded.strategy_switch,
    )
    if decision is None:
        raise service.AuthoringBoundaryError("orphan reservation disappeared")
    service.publish(
        binding_path,
        {
            "schema_version": "0.1.0",
            "mandate_sha256": service.sha256_file(root / "authoring_policy/mandate.json"),
            "plan_sha256": service.sha256_file(wr / "plan.json"),
            "reservation": f"authoring_policy/decisions/{decision.sequence:04d}.json",
            "reservation_sha256": service.sha256_file(
                root / f"authoring_policy/decisions/{decision.sequence:04d}.json"
            ),
            "human_approval": False,
            **({"routing_version": "operation_v1"} if corrected else {}),
        },
    )
    validate_current_operation(root, wr)
    return True


def recover_unreserved_workflow_plan(root: Path, workflow_root: Path) -> bool:
    """Price one exact proved partial plan; never execute native work or replace its bytes."""
    from .prebinding_source_successor import validate_prebinding_recovery
    from .workflow import bind_workflow

    wr, plan, request, _ = _workflow(root, workflow_root)
    validate_prebinding_recovery(root, wr)
    # The same bind path used by planning performs all routing, finite-cost and source checks.
    # If publication is interrupted after reserve(), the existing paid-orphan path owns retry.
    bind_workflow(root, wr, plan, request, new_job=False)
    validate_current_operation(root, wr)
    return True


def retry_target(workflow_id: str, step_id: str, input_fingerprint: str, plan_sha256: str) -> str:
    """Bind a native retry to its exact workflow, step, input and immutable plan."""
    return stable_json_digest(
        {
            "workflow": workflow_id,
            "step": step_id,
            "input_fingerprint": input_fingerprint,
            "plan_sha256": plan_sha256,
        }
    )


def _retry_identity(root: Path, workflow_root: Path, decision: AuthoringPolicyDecisionV01):
    """Resolve a retry's owned step and attempt ordinal without accepting another operation."""
    wr, plan, _, mandate = _workflow(root, workflow_root)
    recorded = next(
        (
            item
            for item in service.decisions(root, mandate)
            if item.operation_id == decision.operation_id
        ),
        None,
    )
    prefix = f"{wr.name}."
    operation, separator, number = decision.operation_id.rpartition(".retry")
    if (
        recorded != decision
        or decision.action != "technical_retry"
        or decision.strategy_switch
        or not operation.startswith(prefix)
        or not separator
        or not number.isdigit()
        or int(number) < 1
    ):
        raise service.AuthoringBoundaryError("invalid retry operation identity")
    step_id = operation[len(prefix) :]
    step = next((item for item in plan.steps if item.step_id == step_id), None)
    if step is None or step.execution_mode != "host":
        raise service.AuthoringBoundaryError("retry does not belong to a native plan step")
    expected = retry_target(
        wr.name, step_id, decision.current_source_sha256, service.sha256_file(wr / "plan.json")
    )
    if decision.target_sha256 != expected:
        raise service.AuthoringBoundaryError("retry source or plan binding changed")
    return wr, step_id, int(number) + 1


def _retry_attempts(root: Path, wr: Path, step_id: str, ordinal: int):
    """Find owned attempt files without following linked directories or mixing ordinals."""
    directory = service.contained(root, f"workflows/{wr.name}/attempts/{step_id}")
    paths = []
    for path in directory.glob(f"attempt-{ordinal:04d}-*.json"):
        checked = service.contained(root, path.relative_to(root.resolve()).as_posix())
        paths.append(checked)
    if len(paths) > 1:
        raise service.AuthoringBoundaryError(
            "multiple native attempts claim the same retry ordinal"
        )
    return paths


def recover_retry_reservation(
    root: Path,
    workflow_root: Path,
    step_id: str,
    input_fingerprint: str,
    attempt_count: int,
    cost: AuthoringCostV01,
) -> AuthoringPolicyDecisionV01 | None:
    """Adopt only an exact reserved retry whose next native attempt was never published."""
    validate_current_operation(root, workflow_root)
    _, plan, _, _ = _workflow(root, workflow_root)
    if not any(step.step_id == step_id and step.execution_mode == "host" for step in plan.steps):
        raise service.AuthoringBoundaryError("retry does not belong to a native plan step")
    if attempt_count < 1:
        raise service.AuthoringBoundaryError("retry requires a previous failed attempt")
    target = retry_target(
        workflow_root.name,
        step_id,
        input_fingerprint,
        service.sha256_file(workflow_root / "plan.json"),
    )
    decision = exact_reservation(
        root,
        operation_id=f"{workflow_root.name}.{step_id}.retry{attempt_count}",
        action="technical_retry",
        target_sha256=target,
        current_source_sha256=input_fingerprint,
        cost=cost,
    )
    previous = _retry_attempts(root, workflow_root, step_id, attempt_count)
    if len(previous) != 1:
        raise service.AuthoringBoundaryError("retry requires the exact previous failed attempt")
    saved = WorkflowAttempt.model_validate_json(previous[0].read_bytes())
    if (
        saved.status != "failed"
        or saved.input_fingerprint != input_fingerprint
        or saved.job_id != root.name
        or saved.workflow_id != workflow_root.name
        or saved.step_id != step_id
        or previous[0].name != f"{saved.attempt_id}.json"
        or saved.plan_sha256 != service.sha256_file(workflow_root / "plan.json")
    ):
        raise service.AuthoringBoundaryError(
            "retry previous attempt does not match the same failed input"
        )
    if _retry_attempts(root, workflow_root, step_id, attempt_count + 1):
        raise service.AuthoringBoundaryError(
            "retry native attempt already exists; reconcile its receipt"
        )
    return decision


def close_retry_reservation(
    root: Path,
    decision: AuthoringPolicyDecisionV01,
    *,
    outcome: str,
    attempt_path: Path,
) -> AuthoringOperationResultV01:
    """Close an exact terminal retry receipt once without refunding failed native work."""
    path = _owned_path(root, attempt_path)
    attempt = WorkflowAttempt.model_validate_json(path.read_bytes())
    wr = service.contained(root, f"workflows/{attempt.workflow_id}")
    wr, step_id, ordinal = _retry_identity(root, wr, decision)
    expected_parent = service.contained(root, f"workflows/{wr.name}/attempts/{step_id}")
    if (
        path.parent != expected_parent
        or path.name != f"{attempt.attempt_id}.json"
        or not attempt.attempt_id.startswith(f"attempt-{ordinal:04d}-")
        or attempt.job_id != root.name
        or attempt.step_id != step_id
        or attempt.plan_sha256 != service.sha256_file(wr / "plan.json")
        or attempt.input_fingerprint != decision.current_source_sha256
        or outcome not in {"succeeded", "failed"}
        or attempt.status != outcome
    ):
        raise service.AuthoringBoundaryError(
            "retry result does not match its exact terminal attempt"
        )
    if _retry_attempts(root, wr, step_id, ordinal) != [path]:
        raise service.AuthoringBoundaryError("retry receipt is ambiguous")
    digest = service.sha256_file(path)
    with _lock_transition_guard(root / "authoring_policy/reservation.lock"):
        existing = _recorded_result(root, decision)
        if existing is not None:
            if existing.outcome != outcome or existing.result_sha256 != digest:
                raise service.AuthoringBoundaryError("retry was closed against different evidence")
            return existing
        return service.close(root, decision, outcome=outcome, result_sha256=digest)


def reconcile_retry_reservations(root: Path, workflow_root: Path) -> list[str]:
    """Close orphan terminal retry receipts; never execute or guess unknown running work."""
    wr, _, _, mandate = _workflow(root, workflow_root)
    validate_current_operation(root, wr, require_pending=False)
    closed = []
    for decision in service.decisions(root, mandate):
        if decision.action != "technical_retry" or not decision.operation_id.startswith(
            f"{wr.name}."
        ):
            continue
        if _recorded_result(root, decision) is not None:
            continue
        _, step_id, ordinal = _retry_identity(root, wr, decision)
        paths = _retry_attempts(root, wr, step_id, ordinal)
        if not paths:
            continue
        attempt = WorkflowAttempt.model_validate_json(paths[0].read_bytes())
        if attempt.status == "running":
            continue
        close_retry_reservation(root, decision, outcome=attempt.status, attempt_path=paths[0])
        closed.append(decision.operation_id)
    return closed
