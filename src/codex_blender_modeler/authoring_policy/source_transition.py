"""Zero-extension source repair scope; original lifetime authority remains authoritative."""

import json

from . import service
from .models import AuthoringCostV01, AuthoringPolicyDecisionV03

ACTIONS = {"revision": "change_camera", "material": "revise_local_material", "final_qa": "qa"}


def activate(root, current):
    """Publish the explicit source transition once without granting any extra budget."""
    from ..blender_artifacts import publish_bytes_create_once
    from ..orchestration.locks import _lock_transition_guard
    from .continuation import CONTINUATION_PATH, _validate

    with _lock_transition_guard(root / "authoring_policy/reservation.lock"):
        _validate(root, current.artifact)
        path = service.contained(root, CONTINUATION_PATH)
        raw = service.verify_artifact(root, current.artifact).read_bytes()
        if path.exists():
            if path.read_bytes() != raw:
                raise service.AuthoringBoundaryError("source transition identity changed")
        else:
            if (
                service.sha256_file(root / "analysis/scene_spec.json")
                != current.model.baseline_scene.sha256
            ):
                raise service.AuthoringBoundaryError("source transition baseline changed")
            publish_bytes_create_once(path, raw)
    return service.artifact(root, path)


def valid_source(root, model, mandate, decision):
    """Keep the original V01 prefix and allow only exact V03 source-bound suffix bytes."""
    from .continuation import CONTINUATION_PATH

    if decision.sequence <= model.ledger_sequence:
        return (
            decision.schema_version == "0.1.0" and decision.source_sha256 == mandate.source_sha256
        )
    path = service.contained(root, CONTINUATION_PATH)
    return (
        isinstance(decision, AuthoringPolicyDecisionV03)
        and path.is_file()
        and decision.source_sha256 == model.source_after
        and decision.continuation == service.artifact(root, path)
    )


def guard(root, current, request, plan):
    """Restrict repaired-source workflows to camera-only correction, materials and QA."""
    role = {
        "revise_asset": "revision",
        "material_authoring": "material",
        "visual_qa": "final_qa",
    }.get(plan.intent)
    if (
        role is None
        or current.role not in {None, role}
        or request.execution_policy != "standard"
        or request.delivery_scope != "preview_only"
    ):
        raise service.AuthoringBoundaryError(
            "source repair exceeds remaining camera/material/QA scope"
        )
    if role == "revision":
        from .revision_intent import validate_revision_intent

        intent = validate_revision_intent(root, request, require_current=False)
        if (
            intent is not None
            and service.sha256_file(root / "analysis/scene_spec.json")
            != intent.baseline_scene.sha256
        ):
            _require_completed_camera_promotion(root, current, request, plan, intent)
        if (
            request.revision_strategy != "candidate_review"
            or intent is None
            or intent.purpose != "camera"
        ):
            raise service.AuthoringBoundaryError(
                "source repair revision must be exact camera-only candidate"
            )
    if role == "material":
        from .revision_intent import validate_revision_intent

        intent = validate_revision_intent(root, request)
        if intent is None or intent.purpose != "local_material":
            raise service.AuthoringBoundaryError(
                "source repair material requires actual prior finding"
            )
    if current.workflow_id not in {None, plan.workflow_id}:
        raise service.AuthoringBoundaryError("source repair workflow identity differs")
    from .continuation import require_continuation_operation

    if current.workflow_id is not None:
        require_continuation_operation(root, plan.workflow_id, role)


def _plan_cost(root, workflow_id):
    """Recompute prepaid native costs from the immutable standard plan tool allowlist."""
    from .workflow import HOST_COSTS

    plan = json.loads(service.contained(root, f"workflows/{workflow_id}/plan.json").read_bytes())
    costs = {name: 0 for name in AuthoringCostV01.model_fields}
    for step in plan["steps"]:
        if step["execution_mode"] == "host":
            if step["tool_name"] not in HOST_COSTS:
                raise service.AuthoringBoundaryError("source repair contains unpriced host step")
            for name, count in HOST_COSTS[step["tool_name"]].items():
                costs[name] += count
    return AuthoringCostV01(**costs), plan


def _validate_role(root, model, decision, bases):
    """Verify each new operation or gate against a single fully paid frozen workflow."""
    role = decision.continuation_role
    base_action = ACTIONS[role]
    if decision.action == base_action:
        if role in bases:
            raise service.AuthoringBoundaryError("source repair role already reserved")
        cost, plan = _plan_cost(root, decision.operation_id)
        if (
            decision.cost != cost
            or service.sha256_file(root / f"workflows/{decision.operation_id}/plan.json")
            != decision.target_sha256
        ):
            raise service.AuthoringBoundaryError("source repair native cost/plan differs")
        if decision.strategy_switch:
            raise service.AuthoringBoundaryError("source repair cannot switch strategy")
        expected_intent = {
            "revision": "revise_asset",
            "material": "material_authoring",
            "final_qa": "visual_qa",
        }[role]
        if plan["intent"] != expected_intent:
            raise service.AuthoringBoundaryError("source repair role differs from plan")
        bases[role] = decision.operation_id
        return
    if role not in bases or decision.cost != AuthoringCostV01() or decision.strategy_switch:
        raise service.AuthoringBoundaryError("source repair gate is not prepaid")
    workflow = bases[role]
    _, plan = _plan_cost(root, workflow)
    matches = [
        step
        for step in plan["steps"]
        if decision.operation_id == f"{workflow}.{step['step_id']}" and step.get("approval_gate")
    ]
    expected_action = "promote" if role == "revision" else "routine_gate"
    if len(matches) != 1 or decision.action != expected_action:
        raise service.AuthoringBoundaryError("source repair gate outside exact workflow")


def validate_chain(root, model, items):
    """Validate all charged source-repair records without reopening any historical operation."""
    bases = {}
    for decision in items:
        if decision.sequence <= model.ledger_sequence:
            continue
        if not isinstance(decision, AuthoringPolicyDecisionV03):
            raise service.AuthoringBoundaryError("source repair suffix requires V03 decisions")
        _validate_role(root, model, decision, bases)


def fields(root, current, operation_id, action, cost, strategy_switch, items):
    """Bind only the active new workflow; reserve() still enforces original total ceilings."""
    from .continuation import CONTINUATION_PATH, require_continuation_operation

    if current.role not in ACTIONS or current.workflow_id is None:
        raise service.AuthoringBoundaryError("source repair needs exact operation context")
    require_continuation_operation(root, current.workflow_id, current.role)
    singleton = service.contained(root, CONTINUATION_PATH)
    if (
        not singleton.is_file()
        or singleton.read_bytes() != service.verify_artifact(root, current.artifact).read_bytes()
    ):
        raise service.AuthoringBoundaryError("source repair not exactly activated")
    bases = {}
    for item in items:
        if item.sequence > current.model.ledger_sequence:
            _validate_role(root, current.model, item, bases)
    base_action = ACTIONS[current.role]
    if action == base_action:
        expected_cost, _ = _plan_cost(root, current.workflow_id)
        if (
            current.role in bases
            or operation_id != current.workflow_id
            or cost != expected_cost
            or strategy_switch
        ):
            raise service.AuthoringBoundaryError("source repair role/cost reused or widened")
    else:
        if current.role not in bases or cost != AuthoringCostV01() or strategy_switch:
            raise service.AuthoringBoundaryError("source repair gate not prepaid")
        _, plan = _plan_cost(root, current.workflow_id)
        matches = [
            step
            for step in plan["steps"]
            if operation_id == f"{current.workflow_id}.{step['step_id']}"
            and step.get("approval_gate")
        ]
        if len(matches) != 1 or action != (
            "promote" if current.role == "revision" else "routine_gate"
        ):
            raise service.AuthoringBoundaryError(
                "source repair cannot authorize this action or retry"
            )
    return {
        "schema_version": "0.3.0",
        "source_sha256": current.model.source_after,
        "continuation": service.artifact(root, singleton),
        "continuation_role": current.role,
    }


def _require_completed_camera_promotion(root, current, request, plan, intent):
    """Allow post-promotion state projection only from exact successful immutable evidence."""
    from ..auto_revision.candidate_review_models import AuthoringCandidatePromotionReceiptV01
    from ..auto_revision.candidate_review_service import validate_candidate_review_decision

    if current.workflow_id != plan.workflow_id or request.workflow_id != plan.workflow_id:
        raise service.AuthoringBoundaryError("stale camera baseline without exact resume context")
    steps = [step for step in plan.steps if step.tool_name == "promote_candidate_revision"]
    if len(steps) != 1:
        raise service.AuthoringBoundaryError("stale camera baseline without unique promotion")
    step = steps[0]
    trial_id = step.parameters["trial_id"]
    trial = service.contained(root, f"qa/candidate_reviews/{trial_id}")
    receipt_path = trial / "promotion_receipt.json"
    receipt = AuthoringCandidatePromotionReceiptV01.model_validate_json(receipt_path.read_bytes())
    decision_path = trial / "decision_manifest.json"
    decision = validate_candidate_review_decision(
        root, decision_path, require_current_sources=False
    )
    actual = service.sha256_file(root / "analysis/scene_spec.json")
    if (
        receipt.status != "promoted"
        or receipt.workflow_id != plan.workflow_id
        or receipt.trial_id != trial_id
        or receipt.job_id != root.name
        or receipt.previous_canonical_sha256 != intent.baseline_scene.sha256
        or receipt.candidate_scene_spec_sha256 != decision.candidate_scene_spec.sha256
        or receipt.final_canonical_sha256 != actual
        or receipt.final_canonical_sha256 != receipt.candidate_scene_spec_sha256
        or receipt.decision_sha256 != service.sha256_file(decision_path)
        or decision.workflow_id != plan.workflow_id
        or decision.comparison_kind != "camera_only"
    ):
        raise service.AuthoringBoundaryError("post-promotion camera identity/source differs")
    for artifact in [
        receipt.archived_scene_spec,
        receipt.final_blend,
        receipt.final_inventory,
        receipt.final_validation,
    ]:
        service.verify_artifact(root, artifact)
    policy_path = service.verify_artifact(root, receipt.policy_decision)
    authority = service.parse_decision(policy_path.read_bytes())
    mandate = service.load_mandate(root)
    if (
        authority not in service.decisions(root, mandate)
        or authority.action != "promote"
        or authority.operation_id != f"{plan.workflow_id}.revision.promotion_approval"
        or receipt.approval_identity_sha256 != receipt.policy_decision.sha256
    ):
        raise service.AuthoringBoundaryError("post-promotion camera authority differs")
    result = json.loads(
        service.contained(
            root, f"authoring_policy/results/{authority.sequence:04d}.json"
        ).read_bytes()
    )
    if (
        result.get("outcome") != "succeeded"
        or result.get("decision_sha256") != receipt.policy_decision.sha256
    ):
        raise service.AuthoringBoundaryError("post-promotion authority did not complete")
    attempts = service.contained(root, f"workflows/{plan.workflow_id}/attempts/{step.step_id}")
    receipt_artifact = service.artifact(root, receipt_path)
    matches = []
    for path in attempts.glob("*.json"):
        attempt = json.loads(path.read_bytes())
        if (
            attempt.get("status") == "succeeded"
            and attempt.get("workflow_id") == plan.workflow_id
            and attempt.get("step_id") == step.step_id
            and attempt.get("plan_sha256")
            == service.sha256_file(root / f"workflows/{plan.workflow_id}/plan.json")
            and any(
                item.get("path") == receipt_artifact.path
                and item.get("sha256") == receipt_artifact.sha256
                for item in attempt.get("outputs", [])
            )
        ):
            for item in attempt["outputs"]:
                from .models import AuthoringArtifactV01

                service.verify_artifact(
                    root, AuthoringArtifactV01(path=item["path"], sha256=item["sha256"])
                )
            matches.append(attempt)
    if len(matches) != 1:
        raise service.AuthoringBoundaryError(
            "post-promotion camera has no unique successful attempt"
        )
