"""Exact failed UV-epoch successor validation, without refunds or implicit renewal."""

import json

from . import service
from .detail_epoch import parse_detail_epoch
from .detail_epoch_runtime import _activation, epoch_paths
from .detail_epoch_source_repair import effective_source


def validate_failed_parent(root, model):
    """Require a closed native failure and changed candidate in the same scope."""
    parent = parse_detail_epoch(service.verify_artifact(root, model.parent_proposal).read_bytes())
    if (
        model.epoch_sequence != parent.epoch_sequence + 1
        or model.parent_proposal.path != epoch_paths(parent)[0]
        or model.parent_activation != service.artifact(root, root / epoch_paths(parent)[1])
        or parent.mandate != model.mandate
        or parent.reference != model.reference
        or parent.original_request != model.original_request
        or model.source_before != effective_source(root, parent)
        or model.scope != parent.scope
        or model.baseline_scene.sha256 != parent.baseline_scene.sha256
        or model.appearance_metadata_append != parent.appearance_metadata_append
    ):
        raise ValueError("failed epoch successor expands or changes predecessor scope")
    _activation(root, parent)
    state = json.loads(service.verify_artifact(root, model.failed_workflow_state).read_bytes())
    attempt = json.loads(service.verify_artifact(root, model.failed_attempt).read_bytes())
    workflow = state.get("workflow_id")
    if (
        state.get("status") != "failed"
        or attempt.get("status") != "failed"
        or state.get("job_id") != root.name
        or attempt.get("job_id") != root.name
        or attempt.get("workflow_id") != workflow
        or model.failed_workflow_state.path != f"workflows/{workflow}/state.json"
        or not model.failed_attempt.path.startswith(f"workflows/{workflow}/attempts/")
        or attempt.get("step_id") != "revision.evaluate"
        or attempt.get("reason_code") != "host_failure"
        or attempt.get("error_type") != "BlenderRunError"
        or not attempt.get("error_message")
        or not attempt.get("completed_at")
    ):
        raise ValueError("successor lacks an exact terminal native UV failure")
    binding = json.loads((root / f"workflows/{workflow}/authoring_binding.json").read_bytes())
    decision_path = service.contained(root, binding["reservation"])
    decision = service.parse_decision(decision_path.read_bytes())
    result = json.loads(
        (root / f"authoring_policy/results/{decision.sequence:04d}.json").read_bytes()
    )
    if (
        decision.schema_version != "0.5.0"
        or decision.epoch != model.parent_proposal
        or decision.epoch_role != "uv_only"
        or decision.action != "author_uv"
        or decision.operation_id != workflow
        or decision.source_sha256 != model.source_before
        or binding["reservation_sha256"] != service.sha256_file(decision_path)
        or attempt.get("plan_sha256") != decision.target_sha256
        or state.get("plan_sha256") != decision.target_sha256
        or result.get("outcome") != "failed"
        or result.get("decision_sha256") != service.sha256_file(decision_path)
        or result.get("result_sha256") != model.failed_attempt.sha256
    ):
        raise ValueError("successor failure is not the parent's exact charged closed UV attempt")
    if (
        model.failed_attempt not in model.findings
        or model.failed_workflow_state not in model.findings
    ):
        raise ValueError("successor reason must retain actual failed attempt and state")
    corrected = service.verify_artifact(root, model.corrected_candidate)
    old = root / f"workflows/{workflow}/artifacts/r/revision_plan.json"
    if not old.is_file() or service.sha256_file(corrected) == service.sha256_file(old):
        raise ValueError("successor must bind a distinct corrected candidate")
    return parent
