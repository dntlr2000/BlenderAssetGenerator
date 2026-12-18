"""Actual failed native geometry evidence, never a successful QA review or human acceptance."""

import json
from typing import Literal

from pydantic import Field

from . import service
from .models import AuthoringArtifactV01, StrictModel


class QualityNativeFailureBasisV01(StrictModel):
    """Close a real failed topology candidate and carry an unchanged unresolved material review."""

    schema_version: Literal["0.1.0"] = "0.1.0"
    kind: Literal["quality_native_failure_basis"] = "quality_native_failure_basis"
    parent_proposal: AuthoringArtifactV01
    workflow_state: AuthoringArtifactV01
    failed_attempt: AuthoringArtifactV01
    base_decision: AuthoringArtifactV01
    base_result: AuthoringArtifactV01
    inspection_decision: AuthoringArtifactV01
    inspection_result: AuthoringArtifactV01
    inspection_receipt: AuthoringArtifactV01
    topology_inventory: AuthoringArtifactV01
    candidate_scene: AuthoringArtifactV01
    candidate_blend: AuthoringArtifactV01
    canonical_scene: AuthoringArtifactV01
    canonical_modeling_plan: AuthoringArtifactV01
    retained_material_review: AuthoringArtifactV01
    retained_material_plan_snapshot: AuthoringArtifactV01
    diagnostic: AuthoringArtifactV01
    diagnostic_script: AuthoringArtifactV01
    diagnostic_native_log: AuthoringArtifactV01
    bevel_width_reductions: dict[str, float] = Field(min_length=1)
    independent_diagnostic_native_calls: Literal[1] = 1
    material_evidence_kind: Literal["unchanged_prior_unresolved_review"] = (
        "unchanged_prior_unresolved_review"
    )
    quality_satisfied: Literal[False] = False
    human_approval: Literal[False] = False


class QualityNativeFailureBasisV02(StrictModel):
    """Bind direct paid candidate inspection failure, not a fabricated reinspection operation."""

    schema_version: Literal["0.2.0"] = "0.2.0"
    kind: Literal["quality_native_failure_basis"] = "quality_native_failure_basis"
    parent_proposal: AuthoringArtifactV01
    workflow_state: AuthoringArtifactV01
    failed_attempt: AuthoringArtifactV01
    base_decision: AuthoringArtifactV01
    base_result: AuthoringArtifactV01
    candidate_validation: AuthoringArtifactV01
    baseline_inventory: AuthoringArtifactV01
    inspector_source: AuthoringArtifactV01
    topology_inventory: AuthoringArtifactV01
    candidate_scene: AuthoringArtifactV01
    candidate_blend: AuthoringArtifactV01
    canonical_scene: AuthoringArtifactV01
    canonical_modeling_plan: AuthoringArtifactV01
    retained_material_review: AuthoringArtifactV01
    retained_material_plan_snapshot: AuthoringArtifactV01
    bevel_width_reductions: dict[str, float] = Field(min_length=1)
    correction_status: Literal["unverified_finite_candidate_hypothesis"] = (
        "unverified_finite_candidate_hypothesis"
    )
    independent_diagnostic_native_calls: Literal[0] = 0
    material_evidence_kind: Literal["unchanged_prior_unresolved_review"] = (
        "unchanged_prior_unresolved_review"
    )
    quality_satisfied: Literal[False] = False
    human_approval: Literal[False] = False


def parse_native_failure_basis(raw):
    """Dispatch exact old reinspection and new direct-inspection evidence without migration."""
    value = json.loads(raw)
    version = value.get("schema_version")
    if version == "0.1.0":
        return QualityNativeFailureBasisV01.model_validate(value)
    if version == "0.2.0":
        return QualityNativeFailureBasisV02.model_validate(value)
    raise ValueError("unsupported native failure basis version")


def is_native_failure_basis(root, model):
    """Select an explicit typed evidence kind without relabeling legacy visual reviews."""
    return (
        json.loads(service.verify_artifact(root, model.basis_review).read_bytes()).get("kind")
        == "quality_native_failure_basis"
    )


def validate_failed_native_parent(root, model, parent):
    """Require closed paid failures, actual degeneracy and exact limited corrective scope."""
    from ..models import SceneSpec
    from ..orchestration.models import WorkflowAttempt, WorkflowPlan, WorkflowRequest, WorkflowState
    from .detail_epoch_source_repair import decision_source
    from .diagnostics import validate_qa_review

    basis = parse_native_failure_basis(
        service.verify_artifact(root, model.basis_review).read_bytes()
    )

    def read(ref):
        """Verify every declared artifact before using its machine-readable content."""
        return service.verify_artifact(root, ref).read_bytes()

    for field in type(basis).model_fields:
        ref = getattr(basis, field)
        if isinstance(ref, AuthoringArtifactV01):
            read(ref)
    state = WorkflowState.model_validate_json(read(basis.workflow_state))
    attempt = WorkflowAttempt.model_validate_json(read(basis.failed_attempt))
    paid = service.parse_decision(read(basis.base_decision))
    direct = isinstance(basis, QualityNativeFailureBasisV02)
    inspected = None if direct else service.parse_decision(read(basis.inspection_decision))
    owner = state.workflow_id
    folder = root / f"workflows/{owner}"
    plan = WorkflowPlan.model_validate_json((folder / "plan.json").read_bytes())
    request = WorkflowRequest.model_validate_json((folder / "request.json").read_bytes())
    binding = json.loads((folder / "authoring_binding.json").read_bytes())
    base_result = json.loads(read(basis.base_result))
    inspection_result = {} if direct else json.loads(read(basis.inspection_result))
    receipt = {} if direct else json.loads(read(basis.inspection_receipt))
    inventory = json.loads(read(basis.topology_inventory))
    if (
        parent.schema_version != "0.5.0"
        or basis.parent_proposal != model.parent_proposal
        or basis.workflow_state != model.parent_material_workflow_state
        or model.basis_review not in model.findings
        or basis.workflow_state not in model.findings
        or basis.workflow_state.path != f"workflows/{owner}/state.json"
        or state.job_id != root.name
        or state.status != "failed"
        or state.current_step_id != "revision.evaluate"
        or attempt.workflow_id != owner
        or attempt.step_id != "revision.evaluate"
        or attempt.status != "failed"
        or attempt.error_message != "exterior detail native topology is missing or degenerate"
        or attempt.plan_sha256 != state.plan_sha256
        or state.plan_sha256 != service.sha256_file(folder / "plan.json")
        or state.request_sha256 != service.sha256_file(folder / "request.json")
        or plan.workflow_id != owner
        or request.workflow_id != owner
        or request.authoring_detail_epoch is None
        or request.authoring_detail_epoch.sha256 != model.parent_proposal.sha256
        or paid.schema_version != "0.6.0"
        or paid.action != "revise_structure"
        or paid.epoch != model.parent_proposal
        or paid.operation_id != owner
        or paid.epoch_role != "structural_detail"
        or paid.source_sha256 != decision_source(root, parent, paid.sequence)
        or binding["reservation"] != basis.base_decision.path
        or binding["reservation_sha256"] != basis.base_decision.sha256
        or paid.target_sha256 != state.plan_sha256
        or base_result.get("outcome") != "failed"
        or base_result.get("decision_sha256") != basis.base_decision.sha256
        or base_result.get("result_sha256") != basis.failed_attempt.sha256
        or basis.canonical_scene != model.baseline_scene
        or basis.canonical_scene != parent.baseline_scene
        or basis.canonical_modeling_plan != model.retained_modeling_plan
    ):
        raise ValueError("failed native quality parent exact binding differs")
    if direct:
        validate_direct_inspection(root, basis, parent, plan, paid, inventory, read)
        from ..revision import preview_revision_plan

        evaluation = next(s for s in plan.steps if s.tool_name == "evaluate_candidate_revision")
        baseline_path = root / basis.candidate_scene.path.replace("/candidate/", "/baseline/")
        if service.sha256_file(baseline_path) != parent.baseline_scene.sha256:
            raise ValueError("direct failed trial baseline differs from retained canonical")
        expected_candidate, _ = preview_revision_plan(
            scene_spec_path=baseline_path,
            plan_path=service.contained(root, evaluation.parameters["revision_plan_path"]),
        )
        if expected_candidate != SceneSpec.model_validate_json(read(basis.candidate_scene)):
            raise ValueError("direct failed candidate differs from its paid revision")
    else:
        if (
            inspected.schema_version != "0.7.0"
            or inspected.epoch != model.parent_proposal
            or inspected.operation_id != owner + ".topology_reinspection"
            or inspected.source_sha256 != decision_source(root, parent, inspected.sequence)
            or inspection_result.get("outcome") != "failed"
            or inspection_result.get("decision_sha256") != basis.inspection_decision.sha256
            or inspection_result.get("result_sha256") != basis.inspection_receipt.sha256
            or receipt.get("status") != "failed"
            or receipt.get("additional_native_calls") != 1
            or receipt.get("source_blend") != basis.candidate_blend.model_dump()
        ):
            raise ValueError("failed reinspection parent exact binding differs")
        from .detail_epoch_native_checkpoint import DetailEpochSourceRepairV04

        checkpoint = DetailEpochSourceRepairV04.model_validate_json(
            read(inspected.native_stage_repair)
        )
        if (
            checkpoint.stage_proof["candidate"] != basis.candidate_scene
            or checkpoint.stage_proof["candidate_blend"] != basis.candidate_blend
            or checkpoint.workflow_id != owner
            or basis.inspection_receipt.path
            != (
                f"qa/candidate_reviews/{checkpoint.trial_id}/candidate/build/"
                "topology_reinspection.json"
            )
            or basis.topology_inventory.path
            != f"qa/candidate_reviews/{checkpoint.trial_id}/candidate/build/topology_inventory.json"
        ):
            raise ValueError("failed candidate or retained material differs from immutable parent")
    latest = sorted((folder / "attempts/revision.evaluate").glob("*.json"))
    if not latest or service.sha256_file(latest[-1]) != basis.failed_attempt.sha256:
        raise ValueError("failed native parent must use its latest actual attempt")
    records = [
        service.parse_decision(p.read_bytes())
        for p in sorted((root / "authoring_policy/decisions").glob("*.json"))
    ]
    current = [d for d in records if getattr(d, "epoch", None) == model.parent_proposal]
    if (
        not current
        or current[-1].sequence != (paid.sequence if direct else inspected.sequence)
        or (not direct and inspected.sequence != paid.sequence + 1)
    ):
        raise ValueError("failed native parent is not its last paid operation")
    if model.history.reserved_usage != service.usage(
        records
    ) or model.history.ledger_sequence != len(records):
        raise ValueError("failed native successor must retain all charged history")
    # Inspector metadata binds the saved candidate; it does not claim successful QA.
    metadata = inventory.get("topology_inspection", {})
    if (
        metadata.get("source_blend_sha256") != basis.candidate_blend.sha256
        or metadata.get("scene_modified_or_saved") is not False
    ):
        raise ValueError("native failure inventory source differs")
    objects = {o["cbm_id"]: o for o in inventory["objects"] if o.get("cbm_id")}
    failures = {
        key
        for key, obj in objects.items()
        if obj.get("polygon_topology", {}).get("evaluated", {}).get("degenerate_faces", 0) > 0
    }
    if (
        not failures
        or set(basis.bevel_width_reductions) != failures
        or model.scope.bevel_width_reductions != basis.bevel_width_reductions
    ):
        raise ValueError("bevel correction must target exactly actual evaluated failures")
    candidate = SceneSpec.model_validate_json(read(basis.candidate_scene))
    scene_objects = {o.id: o for o in candidate.objects}
    for key, width in basis.bevel_width_reductions.items():
        bevels = [m for m in scene_objects[key].modifiers if m.kind == "bevel"]
        if len(bevels) != 1 or not 0 < width < bevels[0].width:
            raise ValueError("bevel failure correction must strictly reduce its sole bevel")
        if objects[key]["polygon_topology"]["authored"]["degenerate_faces"] != 0:
            raise ValueError("bevel diagnosis cannot conceal authored degenerate geometry")
    if direct:
        if any(width != 0.001 for width in basis.bevel_width_reductions.values()):
            raise ValueError("direct finite corrective hypothesis is limited to exact 1mm")
    else:
        diagnostic = json.loads(read(basis.diagnostic))
        if (
            diagnostic.get("kind") != "independent_failure_diagnostic"
            or diagnostic.get("canonical_write") is not False
            or diagnostic.get("authoring_retry") is not False
            or diagnostic.get("native_calls") != 1
            or diagnostic.get("source_sha256_before") != basis.candidate_blend.sha256
            or diagnostic.get("source_sha256_after") != basis.candidate_blend.sha256
            or set(diagnostic.get("objects", {})) != failures
        ):
            raise ValueError("bevel diagnostic must retain the exact failed saved blend")
        for key, width in basis.bevel_width_reductions.items():
            observed = diagnostic["objects"][key]
            if (
                width != 0.001
                or observed["original"]["zero_faces"]
                != objects[key]["polygon_topology"]["evaluated"]["degenerate_faces"]
                or observed["bevel_1mm"]["zero_faces"] != 0
            ):
                raise ValueError("declared correction lacks its exact independent 1mm diagnostic")
    if model.limits.structural_detail != 1:
        raise ValueError("failed topology successor requires exactly one structural correction")
    material_state = WorkflowState.model_validate_json(read(parent.parent_material_workflow_state))
    material_snapshots = [
        a
        for step in material_state.steps
        for a in step.artifacts
        if a.artifact_id == "material.plan.promoted_snapshot"
    ]
    if (
        material_state.status != "completed"
        or len(material_snapshots) != 1
        or material_snapshots[0].path != basis.retained_material_plan_snapshot.path
        or material_snapshots[0].sha256 != basis.retained_material_plan_snapshot.sha256
        or basis.retained_material_plan_snapshot.sha256
        != service.sha256_file(root / "analysis/material_plan.json")
    ):
        raise ValueError("retained unresolved material bytes changed after the prior review")
    if basis.retained_material_review != parent.basis_review:
        raise ValueError("material evidence is not the retained original unresolved review")
    review = validate_qa_review(
        root, service.verify_artifact(root, basis.retained_material_review), require_current=False
    )
    if review.scene_sha256 != basis.canonical_scene.sha256 or (
        model.limits.local_material
        and not any(f.kind == "local_material" and not f.improved for f in review.findings)
    ):
        raise ValueError("unchanged material work lacks actual prior unresolved evidence")
    return parent


def validate_direct_inspection(root, basis, parent, plan, paid, inventory, read):
    """Bind actual candidate build outputs to the paid trial and tested inspector source."""
    steps = [step for step in plan.steps if step.tool_name == "evaluate_candidate_revision"]
    if len(steps) != 1:
        raise ValueError("direct native failure requires one paid candidate evaluator")
    trial = steps[0].parameters["trial_id"]
    prefix = f"qa/candidate_reviews/{trial}"
    expected = {
        "candidate_scene": f"{prefix}/candidate/scene_spec.json",
        "candidate_blend": f"{prefix}/candidate/build/scene.blend",
        "topology_inventory": f"{prefix}/candidate/build/scene_inventory.json",
        "candidate_validation": f"{prefix}/candidate/build/validation.json",
        "baseline_inventory": f"{prefix}/baseline/build/scene_inventory.json",
    }
    if any(getattr(basis, key).path != path for key, path in expected.items()):
        raise ValueError("direct native failure trial output path differs")
    validation = json.loads(read(basis.candidate_validation))
    baseline = json.loads(read(basis.baseline_inventory))
    if (
        paid.cost.native_calls != 16
        or inventory.get("job_id") != root.name
        or inventory.get("blender_version") != "5.0.1"
        or baseline.get("job_id") != root.name
        or validation.get("ok") is not True
        or validation.get("errors") != []
        or validation.get("runtime", {}).get("blender_version") != "5.0.1"
        or inventory.get("topology_inspection", {}).get("inspector_sha256")
        != basis.inspector_source.sha256
    ):
        raise ValueError("direct native failure runtime/inspection binding differs")
    baseline_blend = service.contained(root, f"{prefix}/baseline/build/scene.blend")
    baseline_topology = baseline.get("topology_inspection", {})
    if (
        baseline.get("blender_version") != "5.0.1"
        or baseline_topology.get("source_blend_sha256") != service.sha256_file(baseline_blend)
        or baseline_topology.get("inspector_sha256") != basis.inspector_source.sha256
        or baseline_topology.get("scene_modified_or_saved") is not False
    ):
        raise ValueError("direct failure baseline inventory provenance differs")
    from ..config import get_settings

    actual_inspector = (
        get_settings().repo_root / "src/codex_blender_modeler/blender_scripts/inspect_scene.py"
    )
    if service.sha256_file(actual_inspector) != basis.inspector_source.sha256:
        raise ValueError("direct failure inspector differs from current tested source")
    objects = {item["cbm_id"]: item for item in baseline["objects"] if item.get("cbm_id")}
    if any(
        target not in objects
        or objects[target].get("polygon_topology", {}).get("evaluated", {}).get("degenerate_faces")
        != 0
        for target in basis.bevel_width_reductions
    ):
        raise ValueError("direct native failure was already present in baseline")
    if (root / f"{prefix}/promotion_receipt.json").exists():
        raise ValueError("direct failed candidate already has a promotion receipt")
