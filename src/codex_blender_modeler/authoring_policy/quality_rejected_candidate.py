"""Exact settled visual nonpass evidence; never reinterpret it as native failure."""

import json
from typing import Literal

from . import service
from .models import AuthoringArtifactV01, StrictModel


class QualityRejectedCandidateBasisV01(StrictModel):
    """One finite correction of a rejected candidate retaining proven bevel correction."""

    schema_version: Literal["0.1.0"] = "0.1.0"
    kind: Literal["quality_rejected_candidate_basis"] = "quality_rejected_candidate_basis"
    parent_proposal: AuthoringArtifactV01
    workflow_state: AuthoringArtifactV01
    base_decision: AuthoringArtifactV01
    base_result: AuthoringArtifactV01
    evaluation_attempt: AuthoringArtifactV01
    candidate_decision: AuthoringArtifactV01
    visual_review: AuthoringArtifactV01
    inherited_native_failure: AuthoringArtifactV01
    canonical_scene: AuthoringArtifactV01
    canonical_modeling_plan: AuthoringArtifactV01
    corrected_revision: AuthoringArtifactV01
    corrected_candidate: AuthoringArtifactV01
    correction_status: Literal["unverified_finite_silhouette_correction"] = (
        "unverified_finite_silhouette_correction"
    )
    threshold_changed: Literal[False] = False
    quality_satisfied: Literal[False] = False
    human_approval: Literal[False] = False


def is_rejected_basis(root, model):
    """Select only the explicit new kind; preserve old evidence interpretation."""
    return (
        json.loads(service.verify_artifact(root, model.basis_review).read_bytes()).get("kind")
        == "quality_rejected_candidate_basis"
    )


def read_basis(root, model):
    """Parse the exact hash-bound basis artifact."""
    return QualityRejectedCandidateBasisV01.model_validate_json(
        service.verify_artifact(root, model.basis_review).read_bytes()
    )


def validate_rejected_parent(root, model, parent):
    """Require settled paid nonpass, native health, unchanged baseline and finite correction."""
    from ..auto_revision.candidate_review_service import validate_candidate_review_decision
    from ..auto_revision.quality_candidate import (
        prove_quality_scope,
        validate_quality_revision_plan,
    )
    from ..models import SceneSpec
    from ..orchestration.models import WorkflowAttempt, WorkflowPlan, WorkflowRequest, WorkflowState
    from ..revision import RevisionPlan, preview_revision_plan
    from .detail_epoch_source_repair import decision_source
    from .diagnostics import validate_candidate_visual_review, validate_qa_review
    from .quality_native_failure import QualityNativeFailureBasisV02, parse_native_failure_basis

    basis = read_basis(root, model)
    for name in type(basis).model_fields:
        reference = getattr(basis, name)
        if isinstance(reference, AuthoringArtifactV01):
            service.verify_artifact(root, reference)
    state = WorkflowState.model_validate_json(
        service.verify_artifact(root, basis.workflow_state).read_bytes()
    )
    owner = state.workflow_id
    folder = root / f"workflows/{owner}"
    plan = WorkflowPlan.model_validate_json((folder / "plan.json").read_bytes())
    request = WorkflowRequest.model_validate_json((folder / "request.json").read_bytes())
    binding = json.loads((folder / "authoring_binding.json").read_bytes())
    paid = service.parse_decision(service.verify_artifact(root, basis.base_decision).read_bytes())
    result = json.loads(service.verify_artifact(root, basis.base_result).read_bytes())
    attempt = WorkflowAttempt.model_validate_json(
        service.verify_artifact(root, basis.evaluation_attempt).read_bytes()
    )
    if (
        parent.schema_version != "0.5.0"
        or basis.parent_proposal != model.parent_proposal
        or basis.workflow_state != model.parent_material_workflow_state
        or model.basis_review not in model.findings
        or basis.workflow_state not in model.findings
        or basis.workflow_state.path != f"workflows/{owner}/state.json"
        or state.job_id != root.name
        or state.status != "cancelled"
        or not (state.cancelled_reason or "").startswith("Authoring candidate rejected")
        or state.current_step_id is not None
        or plan.job_id != root.name
        or request.job_id != root.name
        or plan.workflow_id != owner
        or request.workflow_id != owner
        or state.plan_sha256 != service.sha256_file(folder / "plan.json")
        or state.request_sha256 != service.sha256_file(folder / "request.json")
        or plan.request_sha256 != state.request_sha256
        or request.authoring_detail_epoch is None
        or request.authoring_detail_epoch.sha256 != model.parent_proposal.sha256
        or paid.schema_version != "0.6.0"
        or paid.action != "revise_structure"
        or paid.epoch != model.parent_proposal
        or paid.epoch_role != "structural_detail"
        or paid.operation_id != owner
        or paid.cost.native_calls != 16
        or paid.source_sha256 != decision_source(root, parent, paid.sequence)
        or paid.target_sha256 != state.plan_sha256
        or binding["reservation"] != basis.base_decision.path
        or binding["reservation_sha256"] != basis.base_decision.sha256
        or basis.base_result.path != f"authoring_policy/results/{paid.sequence:04d}.json"
        or result.get("outcome") != "candidate_rejected"
        or result.get("decision_sha256") != basis.base_decision.sha256
        or result.get("result_sha256") != basis.visual_review.sha256
        or basis.canonical_scene.path != "analysis/scene_spec.json"
        or basis.canonical_modeling_plan.path != "analysis/modeling_plan.json"
        or basis.canonical_scene != model.baseline_scene
        or basis.canonical_scene != parent.baseline_scene
        or basis.canonical_modeling_plan != model.retained_modeling_plan
        or basis.canonical_modeling_plan != parent.retained_modeling_plan
    ):
        raise ValueError("rejected candidate exact paid settlement differs")
    evaluated = [step for step in state.steps if step.step_id == "revision.evaluate"]
    readings = [step for step in state.steps if step.step_id == "revision.visual_reading"]
    if (
        len(evaluated) != 1
        or evaluated[0].status != "complete"
        or evaluated[0].input_fingerprint != attempt.input_fingerprint
        or len(readings) != 1
        or readings[0].status != "complete"
    ):
        raise ValueError("rejected state does not retain completed evaluation and reading")
    trial = basis.candidate_decision.path.rsplit("/", 1)[0]
    if not trial.startswith("qa/candidate_reviews/"):
        raise ValueError("rejected candidate trial differs")
    decision = validate_candidate_review_decision(
        root, root / basis.candidate_decision.path, require_current_sources=True
    )
    review = validate_candidate_visual_review(root, trial.split("/")[-1])
    if (
        decision.schema_version != "0.3.0"
        or decision.promotable
        or decision.workflow_id != owner
        or decision.baseline_scene_spec.sha256 != model.baseline_scene.sha256
        or basis.visual_review.path != trial + "/visual_review.json"
        or review.decision != basis.candidate_decision
        or review.comparison != "regressed"
        or not any(f.kind == "structural" and f.regression for f in review.findings)
        or any(
            f.kind in {"integrity", "authority", "recovery_failed", "mesh_defect"}
            for f in review.findings
        )
        or (root / trial / "promotion_receipt.json").exists()
        or (folder / "authoring_gates/revision.promotion_approval.json").exists()
        or attempt.status != "succeeded"
        or attempt.step_id != "revision.evaluate"
        or attempt.workflow_id != owner
        or attempt.plan_sha256 != state.plan_sha256
        or not any(
            o.path == basis.candidate_decision.path and o.sha256 == basis.candidate_decision.sha256
            for o in attempt.outputs
        )
    ):
        raise ValueError(
            "rejected candidate lacks actual successful evaluation and regressed review"
        )
    records = [
        service.parse_decision(p.read_bytes())
        for p in sorted((root / "authoring_policy/decisions").glob("*.json"))
    ]
    inherited = records[: model.history.ledger_sequence]
    if (
        len(inherited) != model.history.ledger_sequence
        or service.usage(inherited) != model.history.reserved_usage
    ):
        raise ValueError("rejected candidate charged history differs")
    parent_records = [d for d in inherited if getattr(d, "epoch", None) == model.parent_proposal]
    if not parent_records or parent_records[-1].sequence != paid.sequence:
        raise ValueError("rejected candidate is not latest paid parent")
    failure = parse_native_failure_basis(
        service.verify_artifact(root, basis.inherited_native_failure).read_bytes()
    )
    if (
        not isinstance(failure, QualityNativeFailureBasisV02)
        or basis.inherited_native_failure != parent.basis_review
        or failure.bevel_width_reductions != {"armor": 0.001}
        or parent.scope.bevel_width_reductions != failure.bevel_width_reductions
        or model.scope.bevel_width_reductions != failure.bevel_width_reductions
        or model.scope.added_object_ids
        or model.limits.structural_detail != 1
        or model.scope.structural_targets != parent.scope.structural_targets
        or model.scope.material_targets != parent.scope.material_targets
    ):
        raise ValueError("rejected candidate cannot broaden inherited proven bevel scope")
    for ref in (failure.base_decision, failure.base_result, failure.failed_attempt):
        expected = (model.history if ref == failure.failed_attempt else parent.history).files.get(
            ref.path
        )
        if expected is None or expected.sha256 != ref.sha256:
            raise ValueError("rejected candidate inherited failure is outside exact parent history")
        service.verify_artifact(root, ref)
    failed_result = json.loads(service.verify_artifact(root, failure.base_result).read_bytes())
    if (
        failed_result.get("outcome") != "failed"
        or failed_result.get("result_sha256") != failure.failed_attempt.sha256
        or failed_result.get("decision_sha256") != failure.base_decision.sha256
    ):
        raise ValueError("inherited native failure was not actually settled")
    inventory = json.loads(service.verify_artifact(root, decision.candidate_inventory).read_bytes())
    objects = {o["cbm_id"]: o for o in inventory["objects"] if o.get("cbm_id")}
    if inventory.get("blender_version") != "5.0.1" or inventory.get("job_id") != root.name:
        raise ValueError("rejected candidate native inventory runtime differs")
    for target in model.scope.structural_targets:
        for phase in ("authored", "evaluated"):
            if (
                objects.get(target, {})
                .get("polygon_topology", {})
                .get(phase, {})
                .get("degenerate_faces")
                != 0
            ):
                raise ValueError("rejected candidate retained topology is not verified healthy")
    previous = SceneSpec.model_validate_json(
        service.verify_artifact(root, decision.candidate_scene_spec).read_bytes()
    )
    armor = next(o for o in previous.objects if o.id == "armor")
    bevels = [m for m in armor.modifiers if m.kind == "bevel"]
    if len(bevels) != 1 or bevels[0].width != 0.001:
        raise ValueError("rejected candidate did not actually use inherited 1mm correction")
    baseline = SceneSpec.model_validate_json(
        service.verify_artifact(root, model.baseline_scene).read_bytes()
    )
    revision_path = service.verify_artifact(root, basis.corrected_revision)
    revision = RevisionPlan.model_validate_json(revision_path.read_bytes())
    validate_quality_revision_plan(revision, baseline, model)
    candidate, _ = preview_revision_plan(
        scene_spec_path=root / model.baseline_scene.path, plan_path=revision_path
    )
    if candidate != SceneSpec.model_validate_json(
        service.verify_artifact(root, basis.corrected_candidate).read_bytes()
    ):
        raise ValueError("rejected correction differs from exact preview")
    prove_quality_scope(root, baseline, candidate, model)
    material = service.verify_artifact(root, failure.retained_material_plan_snapshot)
    if service.sha256_file(material) != service.sha256_file(root / "analysis/material_plan.json"):
        raise ValueError("rejected successor changed unresolved retained material")
    material_review = validate_qa_review(
        root, service.verify_artifact(root, failure.retained_material_review), require_current=False
    )
    if model.limits.local_material and not any(
        f.kind == "local_material" and not f.improved for f in material_review.findings
    ):
        raise ValueError("rejected successor lacks retained actual material need")
    return parent
