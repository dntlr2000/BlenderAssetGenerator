"""Read-only proof of fresh native QA for a finite reference-visible topology correction."""

import json

from . import service


def validate_quality_parent(root, model):
    """Bind the latest completed material QA, retained geometry and full original authority."""
    from . import detail_epoch_runtime as runtime
    from .detail_epoch import parse_detail_epoch
    from .detail_epoch_promotion import _completed_result_matches
    from .detail_epoch_source_repair import decision_source, effective_source
    from .diagnostics import validate_qa_review
    from .uv_diagnostic import diagnostic_parent_completion

    parent = parse_detail_epoch(service.verify_artifact(root, model.parent_proposal).read_bytes())
    if (
        parent.schema_version not in {"0.4.0", "0.5.0"}
        or model.epoch_sequence != parent.epoch_sequence + 1
        or model.parent_proposal.path != runtime.epoch_paths(parent)[0]
        or model.parent_activation != service.artifact(root, root / runtime.epoch_paths(parent)[1])
        or parent.mandate != model.mandate
        or parent.reference != model.reference
        or parent.original_request != model.original_request
        or model.source_before != effective_source(root, parent)
        or model.retained_modeling_plan.path != "analysis/modeling_plan.json"
    ):
        raise ValueError("quality successor predecessor/scope differs")
    runtime._activation(root, parent)
    service.verify_artifact(root, model.retained_modeling_plan)
    service.verify_artifact(root, model.baseline_scene)
    if parent.schema_version == "0.4.0" and (
        model.baseline_scene.sha256 != parent.baseline_scene.sha256
        or model.retained_modeling_plan != parent.retained_modeling_plan
    ):
        raise ValueError("quality successor changed retained UV/modeling inputs")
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
        from .quality_native_failure import is_native_failure_basis, validate_failed_native_parent
        from .quality_rejected_candidate import is_rejected_basis, validate_rejected_parent

        if is_rejected_basis(root, model):
            return validate_rejected_parent(root, model, parent)
        if is_native_failure_basis(root, model):
            return validate_failed_native_parent(root, model, parent)
        if model.scope.bevel_width_reductions:
            raise ValueError("bevel width changes require exact failed-native parent evidence")
        state = json.loads(
            service.verify_artifact(root, model.parent_material_workflow_state).read_bytes()
        )
        owner = state.get("workflow_id")
        if (
            model.parent_material_workflow_state.path != f"workflows/{owner}/state.json"
            or state.get("job_id") != root.name
            or state.get("status") != "completed"
        ):
            raise ValueError("quality successor requires exact completed parent workflow")
        folder = root / f"workflows/{owner}"
        plan = json.loads((folder / "plan.json").read_bytes())
        binding = json.loads((folder / "authoring_binding.json").read_bytes())
        paid_path = service.contained(root, binding["reservation"])
        paid = service.parse_decision(paid_path.read_bytes())
        if (
            paid.schema_version not in {"0.5.0", "0.6.0"}
            or paid.action not in {"revise_local_material", "revise_structure", "qa"}
            or paid.epoch != model.parent_proposal
            or paid.epoch_role not in {"material", "structural_detail", "final_qa"}
            or paid.operation_id != owner
            or paid.source_sha256 != decision_source(root, parent, paid.sequence)
            or paid.target_sha256 != service.sha256_file(folder / "plan.json")
            or binding["reservation_sha256"] != service.sha256_file(paid_path)
            or state.get("plan_sha256") != paid.target_sha256
            or plan.get("request_sha256") != service.sha256_file(folder / "request.json")
        ):
            raise ValueError("quality successor workflow is not its exact paid parent")
        result = json.loads(
            (root / f"authoring_policy/results/{paid.sequence:04d}.json").read_bytes()
        )
        if (
            result.get("outcome") != "succeeded"
            or result.get("decision_sha256") != service.sha256_file(paid_path)
            or not (
                diagnostic_parent_completion(
                    root, owner, model.parent_proposal, state, result.get("result_sha256")
                )
                or _completed_result_matches(root, owner, state, result.get("result_sha256"))
            )
        ):
            raise ValueError("quality successor parent completion is not proven")
        material_records = [
            service.parse_decision(p.read_bytes())
            for p in sorted((root / "authoring_policy/decisions").glob("*.json"))
        ]
        material_records = [
            p
            for p in material_records
            if p.schema_version in {"0.5.0", "0.6.0"}
            and p.epoch == model.parent_proposal
            and p.action in {"revise_local_material", "revise_structure", "qa"}
        ]
        if not material_records or material_records[-1].sequence != paid.sequence:
            raise ValueError("quality successor must use latest paid material result")
        if (
            model.basis_review not in model.findings
            or model.parent_material_workflow_state not in model.findings
            or not model.basis_review.path.startswith(f"workflows/{owner}/")
        ):
            raise ValueError("quality successor must retain exact native regression review")
        if model.basis_review.sha256 in {a.sha256 for a in parent.findings}:
            raise ValueError("quality successor requires a fresh reviewed result")
        review = validate_qa_review(
            root, service.verify_artifact(root, model.basis_review), require_current=False
        )
        if review.scene_sha256 != model.baseline_scene.sha256 or not all(
            any(f.kind == kind and not f.improved for f in review.findings)
            for kind, enabled in (
                ("structural", model.limits.structural_detail),
                ("local_material", model.limits.local_material),
            )
            if enabled
        ):
            raise ValueError(
                "quality successor lacks current-scene structural and material findings"
            )
        reports = [p for p in (folder / "attempts").rglob("*.json")]
        if not any(
            (a := json.loads(p.read_bytes())).get("status") == "succeeded"
            and a.get("workflow_id") == owner
            and a.get("plan_sha256") == paid.target_sha256
            and any(o.get("sha256") == review.qa_report.sha256 for o in a.get("outputs", []))
            for p in reports
        ):
            raise ValueError("quality successor QA has no actual successful native attempt")
    finally:
        runtime._ACTIVE.reset(token)
    return parent
