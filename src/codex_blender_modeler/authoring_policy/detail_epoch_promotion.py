"""Prove the single funded geometry transition without replaying native promotion."""

import json

from . import service


def validate_promoted_scene(root, model, actual, workflow_id=None, *, expected_source=None):
    """Accept a changed scene only from exact successful epochal promotion evidence.

    Material builds can legitimately replace canonical blend/inventory files later;
    this verifies immutable scene promotion evidence, not the current material build.
    Ordinary workflow build/QA guards still validate those current native outputs.
    """
    from ..auto_revision.candidate_review_models import AuthoringCandidatePromotionReceiptV01
    from ..auto_revision.candidate_review_service import validate_candidate_review_decision
    from .detail_epoch_runtime import (
        AuthoringDetailEpochDecisionV05,
        AuthoringQualityEpochDecisionV06,
        epoch_paths,
    )
    from .detail_epoch_source_repair import decision_source

    proposal_path, _, _ = epoch_paths(model)
    singleton = service.artifact(root, service.contained(root, proposal_path))
    matches = []
    for path in sorted((root / "authoring_policy/decisions").glob("*.json")):
        raw = json.loads(path.read_bytes())
        if raw.get("sequence", 0) <= model.history.ledger_sequence:
            continue
        if raw.get("action") != "promote":
            continue
        quality = model.schema_version == "0.5.0"
        authority = (
            AuthoringQualityEpochDecisionV06 if quality else AuthoringDetailEpochDecisionV05
        ).model_validate_json(path.read_bytes())
        owner, separator, gate = authority.operation_id.partition(".")
        if (
            not separator
            or gate != "revision.promotion_approval"
            or authority.epoch != singleton
            or authority.schema_version != ("0.6.0" if quality else "0.5.0")
            or authority.epoch_role != ("structural_detail" if quality else "uv_only")
            or authority.source_sha256
            != (
                expected_source
                if expected_source is not None
                else decision_source(root, model, authority.sequence)
            )
            or authority.job_id != root.name
            or authority.mandate_sha256 != model.mandate.sha256
        ):
            raise service.AuthoringBoundaryError("epoch promotion authority differs")
        if workflow_id is not None and owner != workflow_id:
            raise service.AuthoringBoundaryError("stale workflow cannot inherit another promotion")
        plan_path = service.contained(root, f"workflows/{owner}/plan.json")
        plan = json.loads(plan_path.read_bytes())
        steps = [s for s in plan["steps"] if s.get("tool_name") == "promote_candidate_revision"]
        if len(steps) != 1 or plan["workflow_id"] != owner or plan["job_id"] != root.name:
            raise service.AuthoringBoundaryError("epoch promotion plan differs")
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
            or decision.comparison_kind != ("exterior_detail_improved" if quality else "uv_only")
            or receipt.decision_sha256 != service.sha256_file(decision_path)
            or receipt.policy_decision.path != policy.path
            or receipt.policy_decision.sha256 != policy.sha256
            or receipt.approval_identity_sha256 != policy.sha256
        ):
            raise service.AuthoringBoundaryError("epoch promotion scene/receipt differs")
        service.verify_artifact(root, receipt.archived_scene_spec)
        service.verify_artifact(root, decision.candidate_scene_spec)
        result = json.loads(
            service.contained(
                root, f"authoring_policy/results/{authority.sequence:04d}.json"
            ).read_bytes()
        )
        if (
            result.get("outcome") != "succeeded"
            or result.get("decision_sha256") != policy.sha256
            or result.get("result_sha256") != actual
        ):
            raise service.AuthoringBoundaryError("epoch promotion policy did not complete")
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
            from .postpromotion_reconciliation import validate_reconciled_promotion

            failed = [json.loads(p.read_bytes()) for p in attempts.glob("*.json")]
            reconciled = None
            if not successful and len(failed) == 1:
                reconciled = validate_reconciled_promotion(
                    root,
                    owner,
                    plan_sha256=service.sha256_file(plan_path),
                    input_fingerprint=failed[0].get("input_fingerprint"),
                )
            if reconciled is None:
                raise service.AuthoringBoundaryError(
                    "epoch promotion lacks unique successful attempt"
                )
        if receipt.status != "promoted" or not decision.promotable:
            raise service.AuthoringBoundaryError("UV promotion was not successful")
        matches.append(
            {
                "decision": service.artifact(root, decision_path),
                "receipt": receipt_artifact,
                "inventory": decision.candidate_inventory,
                "scene_artifact": decision.candidate_scene_spec,
                "policy_decision": policy,
            }
        )
    if len(matches) != 1 or service.sha256_file(root / "analysis/scene_spec.json") != actual:
        raise service.AuthoringBoundaryError("changed scene has no unique epochal promotion")

    return matches[0]


def validate_epoch_uv_promotion(root, epoch_model):
    """Return exact immutable UV predecessor proof for a separate metadata append phase."""
    if epoch_model.schema_version == "0.4.0" or (
        epoch_model.schema_version == "0.5.0" and epoch_model.limits.structural_detail == 0
    ):
        from .detail_epoch import parse_detail_epoch
        from .detail_epoch_runtime import _activation, epoch_paths

        service.verify_artifact(root, epoch_model.baseline_scene)
        service.verify_artifact(root, epoch_model.retained_modeling_plan)
        parent = parse_detail_epoch(
            service.verify_artifact(root, epoch_model.parent_proposal).read_bytes()
        )
        if (
            parent.epoch_sequence + 1 != epoch_model.epoch_sequence
            or epoch_model.parent_proposal.path != epoch_paths(parent)[0]
            or parent.mandate != epoch_model.mandate
            or parent.reference != epoch_model.reference
            or epoch_model.schema_version == "0.4.0"
            and parent.scope != epoch_model.scope
            or epoch_model.parent_activation
            != service.artifact(root, root / epoch_paths(parent)[1])
        ):
            raise service.AuthoringBoundaryError("retained UV parent chain differs")
        _activation(root, parent)
        return validate_epoch_uv_promotion(root, parent)
    actual = service.sha256_file(root / "analysis/scene_spec.json")
    if actual == epoch_model.baseline_scene.sha256:
        raise service.AuthoringBoundaryError("UV predecessor has not been promoted")
    return validate_promoted_scene(root, epoch_model, actual)


def validate_uv_checkpoint(
    root, model, actual, expected_source, ledger_sequence, ledger_head_sha256
):
    """Prove a completed UV-only checkpoint without resolving mutable runtime authority."""
    from .detail_epoch_runtime import AuthoringDetailEpochDecisionV05

    paths = sorted((root / "authoring_policy/decisions").glob("*.json"))
    if (
        len(paths) != ledger_sequence
        or not paths
        or service.sha256_file(paths[-1]) != ledger_head_sha256
    ):
        raise service.AuthoringBoundaryError("UV checkpoint ledger prefix differs")
    proof = validate_promoted_scene(root, model, actual, expected_source=expected_source)
    promotion = AuthoringDetailEpochDecisionV05.model_validate_json(
        service.verify_artifact(root, proof["policy_decision"]).read_bytes()
    )
    owner = promotion.operation_id.partition(".")[0]
    state_path = service.contained(root, f"workflows/{owner}/state.json")
    state = json.loads(state_path.read_bytes())
    plan_path = service.contained(root, f"workflows/{owner}/plan.json")
    if (
        state.get("status") != "completed"
        or state.get("workflow_id") != owner
        or state.get("job_id") != root.name
        or state.get("plan_sha256") != service.sha256_file(plan_path)
    ):
        raise service.AuthoringBoundaryError("UV checkpoint workflow is not exactly completed")
    base = []
    records = {}
    for path in paths[model.history.ledger_sequence :]:
        decision = AuthoringDetailEpochDecisionV05.model_validate_json(path.read_bytes())
        if (
            decision.epoch != promotion.epoch
            or decision.epoch_role != "uv_only"
            or decision.source_sha256 != expected_source
            or decision.job_id != root.name
            or decision.mandate_sha256 != model.mandate.sha256
            or decision.operation_id.partition(".")[0] != owner
        ):
            raise service.AuthoringBoundaryError("UV checkpoint contains another operation")
        result_path = root / f"authoring_policy/results/{decision.sequence:04d}.json"
        result = json.loads(result_path.read_bytes())
        if result.get("outcome") != "succeeded" or result.get(
            "decision_sha256"
        ) != service.sha256_file(path):
            raise service.AuthoringBoundaryError("UV checkpoint has an unclosed operation")
        if decision.action == "author_uv":
            if (
                decision.operation_id != owner
                or decision.target_sha256 != service.sha256_file(plan_path)
                or not _completed_result_matches(root, owner, state, result.get("result_sha256"))
            ):
                raise service.AuthoringBoundaryError("UV checkpoint base result differs")
            base.append(decision)
        records[f"policy_decision_{decision.sequence:04d}"] = service.artifact(root, path)
        records[f"policy_result_{decision.sequence:04d}"] = service.artifact(root, result_path)
    if len(base) != 1:
        raise service.AuthoringBoundaryError("UV checkpoint lacks one completed base operation")
    # validate_promoted_scene already proves the exact unique successful native attempt.
    plan = json.loads(plan_path.read_bytes())
    step = next(s for s in plan["steps"] if s["tool_name"] == "promote_candidate_revision")
    for path in (root / f"workflows/{owner}/attempts/{step['step_id']}").glob("*.json"):
        attempt = json.loads(path.read_bytes())
        if (
            attempt.get("status") == "succeeded"
            and attempt.get("workflow_id") == owner
            and attempt.get("step_id") == step["step_id"]
            and attempt.get("plan_sha256") == service.sha256_file(plan_path)
            and any(
                item.get("path") == proof["receipt"].path
                and item.get("sha256") == proof["receipt"].sha256
                for item in attempt.get("outputs", [])
            )
        ):
            records["promotion_attempt"] = service.artifact(root, path)
    return {**proof, **records, "workflow_state": service.artifact(root, state_path)}


def _completed_result_matches(root, owner, state, digest):
    """Recognize only exact persisted state or the actual pre-description completion state."""
    from ..blender_artifacts import stable_json_digest
    from ..orchestration.models import WorkflowState
    from .workflow import describe_state

    if digest == stable_json_digest(state):
        return True
    if (
        state.get("status") != "completed"
        or state.get("current_step_id") is not None
        or not state.get("steps")
        or any(step.get("status") != "complete" for step in state["steps"])
    ):
        return False
    persisted = WorkflowState.model_validate(state)
    before = persisted.model_copy(update={"next_action": None})
    # resume writes describe_state only after finalize_reservation hashes this state.
    described = describe_state(root, root / f"workflows/{owner}", before)
    if described.model_dump(mode="json") != persisted.model_dump(mode="json"):
        return False
    return digest == stable_json_digest(before.model_dump(mode="json"))
