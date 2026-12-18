"""Recognize only an exact committed quality pair as an authored-model transition."""

import json

from . import service


def committed_quality_model_hash(root, step, expected_before):
    """Read immutable request/journal ownership; never waive hashes or claim native success."""
    from ..orchestration.models import WorkflowRequest
    from .detail_epoch import parse_detail_epoch
    from .quality_paired import validate_committed_quality_pair

    workflow_id = step.parameters.get("paired_workflow_id")
    if not workflow_id:
        return None
    folder = service.contained(root, f"workflows/{workflow_id}")
    request_path = folder / "request.json"
    if not request_path.is_file():
        return None
    request = WorkflowRequest.model_validate_json(request_path.read_bytes())
    if request.authoring_detail_epoch is None:
        return None
    model = parse_detail_epoch(
        service.verify_artifact(root, request.authoring_detail_epoch).read_bytes()
    )
    if model.schema_version != "0.5.0" or model.paired_modeling_plan is None:
        return None
    journal = root / f"authoring_policy/detail_epochs/{model.epoch_id}/quality_pair"
    if not (journal / "receipt.json").exists():
        return None
    plan = json.loads((folder / "plan.json").read_bytes())
    if (
        request.workflow_id != workflow_id
        or request.job_id != root.name
        or plan["workflow_id"] != workflow_id
        or plan["job_id"] != root.name
        or plan["request_sha256"] != service.sha256_file(request_path)
        or not any(item == step.model_dump(mode="json") for item in plan["steps"])
        or expected_before != model.retained_modeling_plan.sha256
        or request.paired_modeling_plan_sha256 != model.paired_modeling_plan.sha256
        or step.parameters.get("paired_modeling_plan_path") != request.paired_modeling_plan_path
    ):
        raise ValueError("quality ModelingPlan transition differs from immutable workflow")
    validate_committed_quality_pair(root, model)
    intent = json.loads((journal / "intent.json").read_bytes())
    if intent["workflow_id"] != workflow_id:
        raise ValueError("quality ModelingPlan transition belongs to another workflow")
    return model.paired_modeling_plan.sha256
