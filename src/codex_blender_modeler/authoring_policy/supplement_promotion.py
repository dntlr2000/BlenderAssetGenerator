"""Prove the single funded geometry transition without replaying native promotion."""

import json

from . import service


def validate_promoted_scene(root, model, actual, workflow_id=None):
    """Accept a changed scene only from exact successful supplemental promotion evidence.

    Material builds can legitimately replace canonical blend/inventory files later;
    this verifies immutable scene promotion evidence, not the current material build.
    Ordinary workflow build/QA guards still validate those current native outputs.
    """
    from ..auto_revision.candidate_review_models import AuthoringCandidatePromotionReceiptV01
    from ..auto_revision.candidate_review_service import validate_candidate_review_decision
    from .supplement_runtime import SINGLETON, AuthoringSupplementDecisionV04

    if actual == model.baseline_scene.sha256:
        return
    singleton = service.artifact(root, service.contained(root, SINGLETON))
    matches = []
    for path in sorted((root / "authoring_policy/decisions").glob("*.json")):
        raw = json.loads(path.read_bytes())
        if raw.get("sequence", 0) <= model.history.ledger_sequence:
            continue
        if raw.get("action") != "promote":
            continue
        authority = AuthoringSupplementDecisionV04.model_validate_json(path.read_bytes())
        owner, separator, gate = authority.operation_id.partition(".")
        if (
            not separator
            or gate != "revision.promotion_approval"
            or authority.supplement != singleton
            or authority.supplement_role != "revision"
            or authority.source_sha256 != model.proposed_source_sha256
            or authority.job_id != root.name
            or authority.mandate_sha256 != model.mandate.sha256
        ):
            raise service.AuthoringBoundaryError("supplement promotion authority differs")
        if workflow_id is not None and owner != workflow_id:
            raise service.AuthoringBoundaryError("stale workflow cannot inherit another promotion")
        plan_path = service.contained(root, f"workflows/{owner}/plan.json")
        plan = json.loads(plan_path.read_bytes())
        steps = [s for s in plan["steps"] if s.get("tool_name") == "promote_candidate_revision"]
        if len(steps) != 1 or plan["workflow_id"] != owner or plan["job_id"] != root.name:
            raise service.AuthoringBoundaryError("supplement promotion plan differs")
        step = steps[0]
        trial_id = step["parameters"]["trial_id"]
        trial = service.contained(root, f"qa/candidate_reviews/{trial_id}")
        receipt_path = trial / "promotion_receipt.json"
        receipt = AuthoringCandidatePromotionReceiptV01.model_validate_json(
            receipt_path.read_bytes()
        )
        decision_path = trial / "decision_manifest.json"
        decision = validate_candidate_review_decision(
            root, decision_path, require_current_sources=False
        )
        policy = service.artifact(root, path)
        if (
            receipt.workflow_id != owner
            or receipt.trial_id != trial_id
            or receipt.job_id != root.name
            or receipt.previous_canonical_sha256 != model.baseline_scene.sha256
            or receipt.archived_scene_spec.sha256 != model.baseline_scene.sha256
            or receipt.candidate_scene_spec_sha256 != actual
            or receipt.final_canonical_sha256 != actual
            or decision.candidate_scene_spec.sha256 != actual
            or decision.workflow_id != owner
            or decision.comparison_kind == "camera_only"
            or receipt.decision_sha256 != service.sha256_file(decision_path)
            or receipt.policy_decision.path != policy.path
            or receipt.policy_decision.sha256 != policy.sha256
            or receipt.approval_identity_sha256 != policy.sha256
        ):
            raise service.AuthoringBoundaryError("supplement promotion scene/receipt differs")
        service.verify_artifact(root, receipt.archived_scene_spec)
        service.verify_artifact(root, decision.candidate_scene_spec)
        result = json.loads(
            service.contained(
                root, f"authoring_policy/results/{authority.sequence:04d}.json"
            ).read_bytes()
        )
        if result.get("outcome") != "succeeded" or result.get("decision_sha256") != policy.sha256:
            raise service.AuthoringBoundaryError("supplement promotion policy did not complete")
        receipt_artifact = service.artifact(root, receipt_path)
        attempts = service.contained(root, f"workflows/{owner}/attempts/{step['step_id']}")
        successful = []
        for attempt_path in attempts.glob("*.json"):
            attempt = json.loads(attempt_path.read_bytes())
            if (
                attempt.get("status") == "succeeded"
                and attempt.get("workflow_id") == owner
                and attempt.get("step_id") == step["step_id"]
                and attempt.get("plan_sha256") == service.sha256_file(plan_path)
                and any(
                    item.get("path") == receipt_artifact.path
                    and item.get("sha256") == receipt_artifact.sha256
                    for item in attempt.get("outputs", [])
                )
            ):
                successful.append(attempt)
        if len(successful) != 1:
            raise service.AuthoringBoundaryError(
                "supplement promotion lacks unique successful attempt"
            )
        matches.append(receipt)
    if len(matches) != 1 or service.sha256_file(root / "analysis/scene_spec.json") != actual:
        raise service.AuthoringBoundaryError("changed scene has no unique supplemental promotion")
