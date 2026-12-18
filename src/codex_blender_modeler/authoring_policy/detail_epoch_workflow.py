"""Strict workflow scope for one request-authorized finite detail epoch correction."""

from . import service
from .models import AuthoringArtifactV01


def guard_existing_workflow(root, request, plan):
    """Verify the exact staged proposal, role, correction intent and operation identity."""
    from .detail_epoch_runtime import active_context, require_operation
    from .revision_intent import validate_revision_intent

    current = active_context(root)
    reference = getattr(request, "authoring_detail_epoch", None)
    if current is None:
        if reference is not None:
            raise service.AuthoringBoundaryError("detail_epoch workflow requires explicit context")
        return
    if (
        reference is None
        or reference.sha256 != current.artifact.sha256
        or getattr(request, "authoring_continuation", None) is not None
        or getattr(request, "authoring_supplement", None) is not None
    ):
        raise service.AuthoringBoundaryError(
            "detail_epoch request artifact is missing or different"
        )
    service.verify_artifact(
        root, AuthoringArtifactV01(path=reference.path, sha256=reference.sha256)
    )
    from ..orchestration.detail_epoch_scope import _role

    role = _role(plan.intent, current.model)
    if (
        role is None
        or current.role not in {None, role}
        or current.workflow_id not in {None, plan.workflow_id}
        or request.execution_policy != "standard"
        or request.delivery_scope != "preview_only"
        or getattr(request, "include_destination_handoff", False)
        or role in {"uv_only", "structural_detail"}
        and request.revision_strategy != "candidate_review"
    ):
        raise service.AuthoringBoundaryError(
            "detail_epoch exceeds its exact authoring workflow scope"
        )
    if role == "structural_detail":
        validate_quality_pair_selection(
            root, request.paired_modeling_plan_path, request.paired_modeling_plan_sha256
        )
    if role in {"uv_only", "structural_detail", "material"}:
        intent = validate_revision_intent(root, request, require_current=False)
        expected = {
            "uv_only": "uv_authoring",
            "structural_detail": "structural",
            "material": "local_material",
        }[role]
        if intent is None or intent.purpose != expected:
            raise service.AuthoringBoundaryError(
                "detail_epoch requires an exact UV/material finding"
            )
        if role == "uv_only":
            targets_allowed = set(intent.target_ids).issubset(current.model.scope.uv_targets)
        elif role == "structural_detail":
            targets_allowed = (
                bool(intent.target_ids)
                and set(intent.target_ids).issubset(current.model.scope.structural_targets)
                and intent.basis_review == current.model.basis_review
                and intent.baseline_scene.sha256 == current.model.baseline_scene.sha256
            )
        else:
            import json

            scene = json.loads((root / "analysis/scene_spec.json").read_bytes())
            assignments = {obj["id"]: obj["material_id"] for obj in scene["objects"]}
            targets_allowed = bool(intent.target_ids) and all(
                target in assignments
                and assignments[target] in current.model.scope.material_targets
                for target in intent.target_ids
            )
        if not targets_allowed:
            raise service.AuthoringBoundaryError("detail_epoch correction exceeds declared targets")
        if role == "structural_detail":
            _guard_quality_revision_payload(root, plan.workflow_id, intent, current.model)
        if role == "uv_only":
            _guard_revision_payload(
                root,
                plan.workflow_id,
                intent,
                current.model.scope.uv_targets,
            )
        actual = service.sha256_file(root / "analysis/scene_spec.json")
        if actual != intent.baseline_scene.sha256:
            from .detail_epoch_promotion import validate_promoted_scene

            validate_promoted_scene(root, current.model, actual, workflow_id=plan.workflow_id)
    if current.workflow_id is not None:
        require_operation(root, plan.workflow_id, role)


def _guard_revision_payload(root, workflow_id, intent, target_ids):
    """Reject camera, material and membership edits disguised as structural geometry."""
    from ..revision import RevisionPlan

    path = service.contained(root, f"workflows/{workflow_id}/artifacts/r/revision_plan.json")
    if not path.exists():
        return
    from .detail_epoch_runtime import active_context

    current = active_context(root)
    if (
        current is not None
        and current.model.schema_version == "0.3.0"
        and service.sha256_file(path) != current.model.corrected_candidate.sha256
    ):
        raise service.AuthoringBoundaryError(
            "successor UV payload differs from exact corrected candidate"
        )
    revision = RevisionPlan.model_validate_json(path.read_bytes())
    if revision.job_id != root.name or revision.base_spec_sha256 != intent.baseline_scene.sha256:
        raise service.AuthoringBoundaryError("detail_epoch revision source differs from intent")
    for operation in revision.operations:
        if (
            operation.target_type != "object"
            or operation.target_id not in target_ids
            or operation.target_id not in intent.target_ids
            or operation.path[0] != "geometry"
        ):
            raise service.AuthoringBoundaryError(
                "detail_epoch structural payload exceeds geometry scope"
            )


def guard_workflow_scope(root, request, plan):
    """Activate only the exact newly bound workflow after its full scope is checked."""
    from .detail_epoch_runtime import activate, active_context, require_operation

    guard_existing_workflow(root, request, plan)
    current = active_context(root)
    if current is None:
        return
    current.workflow_id = plan.workflow_id
    from ..orchestration.detail_epoch_scope import _role

    current.role = _role(plan.intent, current.model)
    require_operation(root, plan.workflow_id, current.role)
    activate(root)


def _guard_quality_revision_payload(root, workflow_id, intent, model):
    """Permit only declared exterior mesh edits and explicit new semantic object appends."""
    from ..models import ObjectSpec
    from ..revision import RevisionPlan

    path = service.contained(root, f"workflows/{workflow_id}/artifacts/r/revision_plan.json")
    if not path.exists():
        return
    from .quality_rejected_candidate import is_rejected_basis, read_basis

    if getattr(model, "basis_review", None) is not None and is_rejected_basis(root, model):
        basis = read_basis(root, model)
        if service.sha256_file(path) != basis.corrected_revision.sha256:
            raise service.AuthoringBoundaryError(
                "rejected correction differs from exact funded revision"
            )
    revision = RevisionPlan.model_validate_json(path.read_bytes())
    if revision.job_id != root.name or revision.base_spec_sha256 != intent.baseline_scene.sha256:
        raise service.AuthoringBoundaryError("quality epoch revision source differs")
    from ..auto_revision.quality_candidate import validate_bevel_operation
    from ..models import SceneSpec

    additions = []
    for operation in revision.operations:
        if (
            operation.target_type == "object"
            and operation.target_id in intent.target_ids
            and operation.target_id in model.scope.structural_targets
            and operation.path[0] == "modifiers"
        ):
            if operation.target_id not in getattr(model.scope, "bevel_width_reductions", {}):
                raise service.AuthoringBoundaryError(
                    "quality epoch payload exceeds exterior geometry scope"
                )
            baseline = SceneSpec.model_validate_json(
                service.verify_artifact(root, intent.baseline_scene).read_bytes()
            )
            validate_bevel_operation(operation, baseline, model)
            continue
        if (
            operation.target_type == "object"
            and operation.target_id in intent.target_ids
            and operation.target_id in model.scope.structural_targets
            and operation.path[0] == "geometry"
        ):
            continue
        if (
            operation.target_type == "scene"
            and operation.op == "append"
            and operation.path == ["objects"]
            and isinstance(operation.value, dict)
        ):
            obj = ObjectSpec.model_validate(operation.value)
            if (
                obj.id in model.scope.added_object_ids
                and obj.material_id in model.scope.material_targets
            ):
                additions.append(obj.id)
                continue
        raise service.AuthoringBoundaryError(
            "quality epoch payload exceeds exterior geometry scope"
        )
    if len(additions) != len(set(additions)):
        raise service.AuthoringBoundaryError("quality epoch duplicate semantic additions")

def validate_quality_pair_selection(root, path, sha256):
    """Bind optional paired plan only to an exact explicit quality epoch artifact."""
    from .detail_epoch_runtime import active_context

    current = active_context(root)
    if current is None or current.model.schema_version != "0.5.0":
        return False
    expected = current.model.paired_modeling_plan
    if expected is None:
        if path is not None or sha256 is not None:
            raise service.AuthoringBoundaryError("quality epoch did not authorize paired plan")
        return False
    if path != expected.path or sha256 != expected.sha256:
        raise service.AuthoringBoundaryError("quality paired plan differs from exact proposal")
    service.verify_artifact(root, expected)
    return True
