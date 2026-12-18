"""Read-only proof for an explicit finite material correction after real visual regression."""

import json

from . import service


def validate_material_parent(root, model):
    """Bind the latest completed material QA, retained geometry and full original authority."""
    from . import detail_epoch_runtime as runtime
    from .detail_epoch import parse_detail_epoch
    from .detail_epoch_promotion import _completed_result_matches
    from .detail_epoch_source_repair import decision_source, effective_source
    from .diagnostics import validate_qa_review

    parent = parse_detail_epoch(service.verify_artifact(root, model.parent_proposal).read_bytes())
    if (
        parent.schema_version not in {"0.3.0", "0.4.0"}
        or model.epoch_sequence != parent.epoch_sequence + 1
        or model.parent_proposal.path != runtime.epoch_paths(parent)[0]
        or model.parent_activation != service.artifact(root, root / runtime.epoch_paths(parent)[1])
        or parent.mandate != model.mandate
        or parent.reference != model.reference
        or parent.original_request != model.original_request
        or model.source_before != effective_source(root, parent)
        or model.scope != parent.scope
        or model.retained_modeling_plan.path != "analysis/modeling_plan.json"
    ):
        raise ValueError("material successor predecessor/scope differs")
    runtime._activation(root, parent)
    service.verify_artifact(root, model.retained_modeling_plan)
    service.verify_artifact(root, model.baseline_scene)
    if parent.schema_version == "0.4.0" and (
        model.baseline_scene.sha256 != parent.baseline_scene.sha256
        or model.retained_modeling_plan != parent.retained_modeling_plan
    ):
        raise ValueError("material successor changed retained UV/modeling inputs")
    # Read the old paid proof under its own exact policy, without enabling any writes.
    context = runtime.EpochContext(
        root.resolve(),
        model.parent_proposal,
        parent,
        validation_source=model.proposed_source_sha256,
    )
    token = runtime._ACTIVE.set(context)
    try:
        runtime._scene(root, parent)
        state = json.loads(
            service.verify_artifact(root, model.parent_material_workflow_state).read_bytes()
        )
        owner = state.get("workflow_id")
        if (
            model.parent_material_workflow_state.path != f"workflows/{owner}/state.json"
            or state.get("job_id") != root.name
            or state.get("status") != "completed"
        ):
            raise ValueError("material successor requires exact completed parent workflow")
        folder = root / f"workflows/{owner}"
        plan = json.loads((folder / "plan.json").read_bytes())
        binding = json.loads((folder / "authoring_binding.json").read_bytes())
        paid_path = service.contained(root, binding["reservation"])
        paid = service.parse_decision(paid_path.read_bytes())
        if (
            paid.schema_version != "0.5.0"
            or paid.action != "revise_local_material"
            or paid.epoch != model.parent_proposal
            or paid.epoch_role != "material"
            or paid.operation_id != owner
            or paid.source_sha256 != decision_source(root, parent, paid.sequence)
            or paid.target_sha256 != service.sha256_file(folder / "plan.json")
            or binding["reservation_sha256"] != service.sha256_file(paid_path)
            or state.get("plan_sha256") != paid.target_sha256
            or plan.get("request_sha256") != service.sha256_file(folder / "request.json")
        ):
            raise ValueError("material successor workflow is not its exact paid parent")
        result = json.loads(
            (root / f"authoring_policy/results/{paid.sequence:04d}.json").read_bytes()
        )
        if (
            result.get("outcome") != "succeeded"
            or result.get("decision_sha256") != service.sha256_file(paid_path)
            or not _completed_result_matches(root, owner, state, result.get("result_sha256"))
        ):
            raise ValueError("material successor parent completion is not proven")
        material_records = [
            service.parse_decision(p.read_bytes())
            for p in sorted((root / "authoring_policy/decisions").glob("*.json"))
        ]
        material_records = [
            p
            for p in material_records
            if p.schema_version == "0.5.0"
            and p.epoch == model.parent_proposal
            and p.action == "revise_local_material"
        ]
        if not material_records or material_records[-1].sequence != paid.sequence:
            raise ValueError("material successor must use latest paid material result")
        if (
            model.basis_review not in model.findings
            or model.parent_material_workflow_state not in model.findings
            or not model.basis_review.path.startswith(f"workflows/{owner}/")
        ):
            raise ValueError("material successor must retain exact native regression review")
        review = validate_qa_review(
            root, service.verify_artifact(root, model.basis_review), require_current=False
        )
        if review.scene_sha256 != model.baseline_scene.sha256 or not any(
            f.kind in {"local_material", "review_disagreement"} and f.regression and not f.improved
            for f in review.findings
        ):
            raise ValueError("material successor lacks current-scene material regression")
        reports = [p for p in (folder / "attempts").rglob("*.json")]
        if not any(
            (a := json.loads(p.read_bytes())).get("status") == "succeeded"
            and a.get("workflow_id") == owner
            and a.get("plan_sha256") == paid.target_sha256
            and any(o.get("sha256") == review.qa_report.sha256 for o in a.get("outputs", []))
            for p in reports
        ):
            raise ValueError("material successor QA has no actual successful native attempt")
    finally:
        runtime._ACTIVE.reset(token)
    return parent
