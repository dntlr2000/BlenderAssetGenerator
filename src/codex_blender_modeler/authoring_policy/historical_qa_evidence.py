"""Read exact historical QA evidence from its owner's proved successful output snapshot."""

import json
from pathlib import Path

from . import service
from .models import AuthoringArtifactV01


def historical_qa_finding_evidence(root, review_path, reference):
    """Resolve only a completed paid review owner's material inspection, never current QA."""
    from ..orchestration.models import WorkflowAttempt, WorkflowPlan, WorkflowRequest, WorkflowState
    from ..orchestration.service import _artifact_fingerprint
    from .detail_epoch import parse_detail_epoch
    from .detail_epoch_source_repair import decision_source

    name = review_path.relative_to(root).as_posix()
    parts = Path(name).parts
    if (
        len(parts) != 5
        or parts[0] != "workflows"
        or parts[2:] != ("artifacts", "authoring", "qa_review.json")
    ):
        raise service.AuthoringBoundaryError("historical QA owner path differs")
    if reference.path != "reports/material_validation.json":
        raise service.AuthoringBoundaryError("historical QA output type unsupported")
    from .diagnostics import AuthoringQAReviewV01

    review = AuthoringQAReviewV01.model_validate_json(review_path.read_bytes())
    if not any(reference in finding.evidence for finding in review.findings):
        raise service.AuthoringBoundaryError("historical QA reference not declared by review")
    owner = parts[1]
    folder = service.contained(root, f"workflows/{owner}")
    request = WorkflowRequest.model_validate_json((folder / "request.json").read_bytes())
    plan = WorkflowPlan.model_validate_json((folder / "plan.json").read_bytes())
    state = WorkflowState.model_validate_json((folder / "state.json").read_bytes())
    binding = json.loads((folder / "authoring_binding.json").read_bytes())
    paid_path = service.contained(root, binding["reservation"])
    paid = service.parse_decision(paid_path.read_bytes())
    if (
        request.workflow_id != owner
        or plan.workflow_id != owner
        or state.workflow_id != owner
        or request.job_id != root.name
        or plan.job_id != root.name
        or state.job_id != root.name
        or request.requested_scope != "material_only"
        or plan.intent != "material_authoring"
        or request.authoring_detail_epoch is None
        or paid.action != "revise_local_material"
        or paid.current_source_sha256 != review.scene_sha256
        or paid.operation_id != owner
        or paid.epoch_role != "material"
        or paid.target_sha256 != service.sha256_file(folder / "plan.json")
        or plan.request_sha256 != service.sha256_file(folder / "request.json")
        or state.plan_sha256 != paid.target_sha256
        or state.request_sha256 != plan.request_sha256
        or binding["reservation_sha256"] != service.sha256_file(paid_path)
        or paid_path.name != f"{paid.sequence:04d}.json"
        or state.status != "completed"
    ):
        raise service.AuthoringBoundaryError("historical QA paid owner binding differs")
    epoch_file = service.verify_artifact(root, paid.epoch)
    epoch = parse_detail_epoch(epoch_file.read_bytes())
    if (
        request.authoring_detail_epoch.sha256 != paid.epoch.sha256
        or paid.source_sha256 != decision_source(root, epoch, paid.sequence)
    ):
        raise service.AuthoringBoundaryError("historical QA source differs")
    service.verify_artifact(root, request.authoring_detail_epoch)
    result = json.loads((root / f"authoring_policy/results/{paid.sequence:04d}.json").read_bytes())
    from .detail_epoch_promotion import _completed_result_matches

    if (
        result.get("outcome") != "succeeded"
        or result.get("decision_sha256") != service.sha256_file(paid_path)
        or not _completed_result_matches(
            root, owner, state.model_dump(mode="json"), result.get("result_sha256")
        )
    ):
        raise service.AuthoringBoundaryError("historical QA completed result differs")
    matches = []
    for step in plan.steps:
        if step.tool_name != "inspect_materials" or step.execution_mode != "host":
            continue
        targets = [
            o
            for o in step.outputs
            if o.source_path == reference.path and o.lifecycle == "workflow_snapshot"
        ]
        if len(targets) != 1:
            continue
        target = targets[0]
        if not target.path.startswith(f"workflows/{owner}/artifacts/"):
            continue
        for file in (folder / "attempts" / step.step_id).glob("*.json"):
            attempt = WorkflowAttempt.model_validate_json(file.read_bytes())
            if (
                attempt.status != "succeeded"
                or attempt.workflow_id != owner
                or attempt.job_id != root.name
                or attempt.step_id != step.step_id
                or attempt.plan_sha256 != paid.target_sha256
            ):
                continue
            outputs = [
                o
                for o in attempt.outputs
                if o.artifact_id == target.artifact_id
                and o.path == target.path
                and o.sha256 == reference.sha256
                and o.integrity == "valid"
            ]
            if len(outputs) != 1:
                continue
            completed = [item for item in state.steps if item.step_id == step.step_id]
            if (
                len(completed) != 1
                or completed[0].status != "complete"
                or completed[0].input_fingerprint != attempt.input_fingerprint
                or _artifact_fingerprint(completed[0].artifacts) != attempt.output_fingerprint
            ):
                raise service.AuthoringBoundaryError("historical QA completion binding differs")
            if attempt.output_fingerprint != _artifact_fingerprint(attempt.outputs):
                raise service.AuthoringBoundaryError("historical QA attempt fingerprint differs")
            snapshot = service.verify_artifact(
                root, AuthoringArtifactV01(path=target.path, sha256=reference.sha256)
            )
            value = json.loads(snapshot.read_bytes())
            if (
                value.get("schema_version") != "0.5.0"
                or value.get("job_id") != root.name
                or value.get("blender_version") != "5.0.1"
                or value.get("ok") is not True
                or value.get("errors") != []
            ):
                raise service.AuthoringBoundaryError("historical QA inspection output invalid")
            matches.append(snapshot)
    if len(matches) != 1:
        raise service.AuthoringBoundaryError(
            "historical QA exact successful snapshot missing or ambiguous"
        )
    return matches[0]
