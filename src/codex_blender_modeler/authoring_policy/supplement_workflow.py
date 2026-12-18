"""Strict workflow scope for one request-authorized finite supplemental correction."""

from . import service
from .models import AuthoringArtifactV01


def guard_existing_workflow(root, request, plan):
    """Verify the exact staged proposal, role, correction intent and operation identity."""
    from .revision_intent import validate_revision_intent
    from .supplement_runtime import active_context, require_operation

    current = active_context(root)
    reference = getattr(request, "authoring_supplement", None)
    if current is None:
        if reference is not None:
            raise service.AuthoringBoundaryError("supplement workflow requires explicit context")
        return
    if (
        reference is None
        or reference.sha256 != current.artifact.sha256
        or getattr(request, "authoring_continuation", None) is not None
    ):
        raise service.AuthoringBoundaryError("supplement request artifact is missing or different")
    service.verify_artifact(
        root, AuthoringArtifactV01(path=reference.path, sha256=reference.sha256)
    )
    role = {
        "revise_asset": "revision",
        "material_authoring": "material",
        "visual_qa": "final_qa",
    }.get(plan.intent)
    if (
        role is None
        or current.role not in {None, role}
        or current.workflow_id not in {None, plan.workflow_id}
        or request.execution_policy != "standard"
        or request.delivery_scope != "preview_only"
        or getattr(request, "include_destination_handoff", False)
        or role == "revision"
        and request.revision_strategy != "candidate_review"
    ):
        raise service.AuthoringBoundaryError(
            "supplement exceeds its exact authoring workflow scope"
        )
    if role in {"revision", "material"}:
        intent = validate_revision_intent(root, request, require_current=False)
        expected = "structural" if role == "revision" else "local_material"
        if intent is None or intent.purpose != expected:
            raise service.AuthoringBoundaryError(
                "supplement requires an exact structural/material finding"
            )
        if not set(intent.target_ids).issubset(current.model.target_ids):
            raise service.AuthoringBoundaryError("supplement correction exceeds declared targets")
        if role == "revision":
            _guard_revision_payload(root, plan.workflow_id, intent, current.model.target_ids)
        actual = service.sha256_file(root / "analysis/scene_spec.json")
        if actual != intent.baseline_scene.sha256:
            from .supplement_promotion import validate_promoted_scene

            validate_promoted_scene(root, current.model, actual, workflow_id=plan.workflow_id)
    if current.workflow_id is not None:
        require_operation(root, plan.workflow_id, role)


def _guard_revision_payload(root, workflow_id, intent, target_ids):
    """Reject camera, material and membership edits disguised as structural geometry."""
    from ..revision import RevisionPlan

    path = service.contained(root, f"workflows/{workflow_id}/artifacts/r/revision_plan.json")
    if not path.exists():
        return
    revision = RevisionPlan.model_validate_json(path.read_bytes())
    if revision.job_id != root.name or revision.base_spec_sha256 != intent.baseline_scene.sha256:
        raise service.AuthoringBoundaryError("supplement revision source differs from intent")
    for operation in revision.operations:
        if (
            operation.target_type != "object"
            or operation.target_id not in target_ids
            or operation.target_id not in intent.target_ids
            or operation.path[0] != "geometry"
        ):
            raise service.AuthoringBoundaryError(
                "supplement structural payload exceeds geometry scope"
            )


def guard_workflow_scope(root, request, plan):
    """Activate only the exact newly bound workflow after its full scope is checked."""
    from .supplement_runtime import activate, active_context, require_operation

    guard_existing_workflow(root, request, plan)
    current = active_context(root)
    if current is None:
        return
    current.workflow_id = plan.workflow_id
    current.role = {
        "revise_asset": "revision",
        "material_authoring": "material",
        "visual_qa": "final_qa",
    }[plan.intent]
    require_operation(root, plan.workflow_id, current.role)
    activate(root)
