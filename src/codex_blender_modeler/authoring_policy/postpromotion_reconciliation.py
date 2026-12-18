"""Source-only recovery of committed native promotion after a host snapshot binding error."""

import json
from datetime import datetime
from typing import Literal

from pydantic import Field

from . import service
from .models import AuthoringArtifactV01, Digest, StrictModel
from .supplement import SupplementSourceValidationV01


class PostPromotionSourceAmendmentV01(StrictModel):
    """Separate native success from failed host bookkeeping without changing paid attempts."""

    schema_version: Literal["0.1.0"] = "0.1.0"
    kind: Literal["postpromotion_source_amendment"] = "postpromotion_source_amendment"
    proposal: AuthoringArtifactV01
    activation: AuthoringArtifactV01
    source_before: Digest
    source_after: Digest
    source_validation: AuthoringArtifactV01
    workflow_id: str
    trial_id: str
    ledger_sequence: int = Field(gt=0)
    ledger: dict[str, AuthoringArtifactV01]
    proof: dict[str, AuthoringArtifactV01]
    added_native_allowance: Literal[0] = 0
    added_role_allowance: Literal[0] = 0
    human_approval: Literal[False] = False
    native_promotion_succeeded: Literal[True] = True
    host_attempt_succeeded: Literal[False] = False
    authority_kind: Literal["request_authorized_host_policy"] = "request_authorized_host_policy"
    reason: str = Field(min_length=1)
    recorded_at: str


class SuccessPromotionSourceAmendmentV01(PostPromotionSourceAmendmentV01):
    """Bind a genuinely completed promotion to tested source with no additional authority."""

    kind: Literal["successful_promotion_source_amendment"] = "successful_promotion_source_amendment"
    host_attempt_succeeded: Literal[True] = True


def success_amendment_path(model):
    """Keep successful-source succession separate from failed-wrapper reconciliation."""
    return (
        f"authoring_policy/detail_epochs/{model.epoch_id}/"
        "successful_promotion_source_amendment.json"
    )


def source_amendment(root, model):
    """Resolve one explicit terminal source proof, rejecting conflicting companions."""
    paths = [
        (root / amendment_path(model), PostPromotionSourceAmendmentV01),
        (root / success_amendment_path(model), SuccessPromotionSourceAmendmentV01),
    ]
    found = [(path, cls) for path, cls in paths if path.exists()]
    if len(found) > 1:
        raise service.AuthoringBoundaryError("conflicting promotion source amendments")
    return None if not found else found[0][1].model_validate_json(found[0][0].read_bytes())


def amendment_path(model):
    """Use one append-only source companion for this exact terminal native checkpoint."""
    return f"authoring_policy/detail_epochs/{model.epoch_id}/postpromotion_source_amendment.json"


def archive_base(model):
    """Keep Windows paths bounded while retaining exact superseded output bytes."""
    return f"authoring_policy/detail_epochs/{model.epoch_id}/postpromotion_history"


def validate_postpromotion_amendment(root, model, item, *, live=False):
    """Validate old paid source, committed pair, exact failed wrapper and actual native receipt."""
    from .detail_epoch_runtime import epoch_paths
    from .normal_promotion_succession import promotion_execution_source

    execution_source = promotion_execution_source(root, model)
    successful = isinstance(item, SuccessPromotionSourceAmendmentV01)
    attempt_key = "successful_attempt" if successful else "failed_attempt"

    def read(ref):
        """Use archived native bytes after material finishing replaces canonical outputs."""
        actual = (
            ref
            if live
            else AuthoringArtifactV01(
                path=f"{archive_base(model)}/{ref.sha256}.blob", sha256=ref.sha256
            )
        )
        return service.verify_artifact(root, actual).read_bytes()

    if (
        model.schema_version != "0.5.0"
        or item.proposal != service.artifact(root, root / epoch_paths(model)[0])
        or item.activation != service.artifact(root, root / epoch_paths(model)[1])
        or item.source_before != execution_source
        or item.source_after == item.source_before
        or datetime.fromisoformat(item.recorded_at).tzinfo is None
        or item.ledger_sequence != model.history.ledger_sequence + 2
    ):
        raise service.AuthoringBoundaryError("postpromotion source identity differs")
    validate_native_promotion_evidence(root, model, item, read, successful=successful)
    p = item.proof
    proof = SupplementSourceValidationV01.model_validate_json(
        service.verify_artifact(root, item.source_validation).read_bytes()
    )
    if (proof.source_before, proof.source_after) != (item.source_before, item.source_after):
        raise service.AuthoringBoundaryError("postpromotion tested source differs")
    for ref in proof.evidence:
        service.verify_artifact(root, ref)
    if live:
        if len(list((root / "authoring_policy/decisions").glob("*.json"))) != item.ledger_sequence:
            raise service.AuthoringBoundaryError("postpromotion live ledger advanced")
        for name, key in [
            ("analysis/scene_spec.json", "scene_after"),
            ("analysis/modeling_plan.json", "model_after"),
        ]:
            if service.sha256_file(root / name) != p[key].sha256:
                raise service.AuthoringBoundaryError("postpromotion canonical changed")
        attempts = list(
            (root / f"workflows/{item.workflow_id}/attempts/revision.promote").glob("*.json")
        )
        if len(attempts) != 1 or service.sha256_file(attempts[0]) != p[attempt_key].sha256:
            raise service.AuthoringBoundaryError("postpromotion additional attempt exists")
    return item.source_after


def validate_native_promotion_evidence(root, model, item, read, *, successful):
    """Validate exact paid/native paired success without granting a source transition."""
    from ..auto_revision.candidate_review_models import AuthoringCandidatePromotionReceiptV01
    from ..orchestration.models import WorkflowAttempt, WorkflowPlan, WorkflowRequest, WorkflowState

    attempt_key = "successful_attempt" if successful else "failed_attempt"
    for ref in [*item.ledger.values(), *item.proof.values()]:
        read(ref)
    for name, ref in item.ledger.items():
        if ref.path != name or service.sha256_file(root / name) != ref.sha256:
            raise service.AuthoringBoundaryError("postpromotion paid ledger changed")
    names = [f"authoring_policy/decisions/{i:04d}.json" for i in range(1, item.ledger_sequence + 1)]
    if sorted(n for n in item.ledger if "/decisions/" in n) != names:
        raise service.AuthoringBoundaryError("postpromotion paid prefix incomplete")
    for name, ref in model.history.files.items():
        if name.startswith(("authoring_policy/decisions/", "authoring_policy/results/")):
            if item.ledger.get(name) is None or item.ledger[name].sha256 != ref.sha256:
                raise service.AuthoringBoundaryError("postpromotion inherited history changed")
    p = item.proof
    required = {
        "request",
        "plan",
        "state",
        attempt_key,
        "receipt",
        "pair_intent",
        "pair_receipt",
        "scene_before",
        "scene_after",
        "model_before",
        "model_after",
        "final_blend",
        "final_inventory",
        "final_validation",
        "candidate_decision",
    }
    if set(p) != required:
        raise service.AuthoringBoundaryError("postpromotion proof closure differs")
    folder = f"workflows/{item.workflow_id}"
    trial = f"qa/candidate_reviews/{item.trial_id}"
    pair_dir = f"authoring_policy/detail_epochs/{model.epoch_id}/quality_pair"
    expected_paths = {
        "request": f"{folder}/request.json",
        "plan": f"{folder}/plan.json",
        "state": f"{folder}/state.json",
        "receipt": f"{trial}/promotion_receipt.json",
        "candidate_decision": f"{trial}/decision_manifest.json",
        "pair_intent": f"{pair_dir}/intent.json",
        "pair_receipt": f"{pair_dir}/receipt.json",
        "scene_before": f"{pair_dir}/scene.before.json",
        "scene_after": f"{pair_dir}/scene.after.json",
        "model_before": f"{pair_dir}/model.before.json",
        "model_after": f"{pair_dir}/model.after.json",
        "final_blend": "blender/scene.blend",
        "final_inventory": "reports/scene_inventory.json",
        "final_validation": "reports/validation.json",
    }
    if any(p[key].path != expected for key, expected in expected_paths.items()) or not p[
        attempt_key
    ].path.startswith(f"{folder}/attempts/revision.promote/attempt-0001-"):
        raise service.AuthoringBoundaryError("postpromotion exact proof paths differ")
    data = {k: json.loads(read(v)) for k, v in p.items() if k != "final_blend"}
    request = WorkflowRequest.model_validate(data["request"])
    plan = WorkflowPlan.model_validate(data["plan"])
    state = WorkflowState.model_validate(data["state"])
    attempt = WorkflowAttempt.model_validate(data[attempt_key])
    receipt = AuthoringCandidatePromotionReceiptV01.model_validate(data["receipt"])
    paid = service.parse_decision(read(item.ledger[names[-2]]))
    promoted = service.parse_decision(read(item.ledger[names[-1]]))
    result_name = f"authoring_policy/results/{promoted.sequence:04d}.json"
    result = json.loads(read(item.ledger[result_name]))
    pair = data["pair_intent"]
    pair_receipt = data["pair_receipt"]
    decision = data["candidate_decision"]
    if (
        paid.schema_version != "0.6.0"
        or promoted.schema_version != "0.6.0"
        or paid.action != "revise_structure"
        or promoted.action != "promote"
        or paid.operation_id != item.workflow_id
        or promoted.operation_id != item.workflow_id + ".revision.promotion_approval"
        or paid.epoch != item.proposal
        or promoted.epoch != item.proposal
        or paid.source_sha256 != item.source_before
        or promoted.source_sha256 != item.source_before
        or result.get("outcome") != "succeeded"
        or result.get("decision_sha256") != item.ledger[names[-1]].sha256
        or result.get("result_sha256") != p["scene_after"].sha256
        or receipt.status != "promoted"
        or receipt.workflow_id != item.workflow_id
        or receipt.trial_id != item.trial_id
        or receipt.policy_decision.model_dump(mode="json")
        != item.ledger[names[-1]].model_dump(mode="json")
        or receipt.previous_canonical_sha256 != model.baseline_scene.sha256
        or p["scene_before"].sha256 != model.baseline_scene.sha256
        or p["model_before"].sha256 != model.retained_modeling_plan.sha256
        or receipt.approval_identity_sha256 != item.ledger[names[-1]].sha256
        or receipt.final_canonical_sha256 != p["scene_after"].sha256
        or receipt.candidate_scene_spec_sha256 != p["scene_after"].sha256
        or receipt.archived_scene_spec.sha256 != p["scene_before"].sha256
        or receipt.final_blend.sha256 != p["final_blend"].sha256
        or receipt.final_inventory.sha256 != p["final_inventory"].sha256
        or receipt.final_validation.sha256 != p["final_validation"].sha256
        or receipt.decision_sha256 != p["candidate_decision"].sha256
        or not decision.get("promotable")
        or decision.get("comparison_kind") != "exterior_detail_improved"
        or pair.get("workflow_id") != item.workflow_id
        or pair.get("epoch_id") != model.epoch_id
        or pair.get("policy") != item.ledger[names[-1]].model_dump(mode="json")
        or pair.get("before")
        != {"scene": model.baseline_scene.sha256, "model": model.retained_modeling_plan.sha256}
        or pair.get("after") != {"scene": p["scene_after"].sha256, "model": p["model_after"].sha256}
        or p["model_after"].sha256 != model.paired_modeling_plan.sha256
        or pair_receipt.get("status") != "committed"
        or pair_receipt.get("intent_sha256") != p["pair_intent"].sha256
        or pair_receipt.get("after") != pair.get("after")
        or request.workflow_id != item.workflow_id
        or plan.workflow_id != item.workflow_id
        or state.workflow_id != item.workflow_id
        or attempt.workflow_id != item.workflow_id
        or state.job_id != root.name
        or attempt.job_id != root.name
        or request.authoring_detail_epoch.sha256 != item.proposal.sha256
        or state.plan_sha256 != p["plan"].sha256
        or plan.request_sha256 != p["request"].sha256
        or paid.target_sha256 != p["plan"].sha256
        or attempt.plan_sha256 != p["plan"].sha256
        or attempt.step_id != "revision.promote"
        or (
            not successful
            and (
                attempt.status != "failed"
                or attempt.outputs
                or attempt.error_type != "OrchestrationArtifactConflict"
                or attempt.error_message
                != "orchestration_artifact_conflict: revision ModelingPlan hash changed"
            )
        )
    ):
        raise service.AuthoringBoundaryError("postpromotion exact native/host evidence differs")
    if successful:
        from ..blender_artifacts import stable_json_digest

        base_result_name = f"authoring_policy/results/{paid.sequence:04d}.json"
        base_result = json.loads(read(item.ledger[base_result_name]))
        kinds = {
            "revision.promoted_scene_spec": "scene_after",
            "revision.promoted_blend": "final_blend",
            "revision.promoted_inventory": "final_inventory",
            "revision.promoted_validation": "final_validation",
            "revision.promotion_receipt": "receipt",
        }
        promote_steps = [step for step in plan.steps if step.step_id == "revision.promote"]
        if len(promote_steps) != 1:
            raise service.AuthoringBoundaryError("successful promotion step differs")
        expected_outputs = {
            output.artifact_id: (output.path, p[kinds[output.artifact_id]].sha256)
            for output in promote_steps[0].outputs
        }
        for output in attempt.outputs:
            service.verify_artifact(
                root, AuthoringArtifactV01(path=output.path, sha256=output.sha256)
            )
        fingerprint = stable_json_digest(
            [
                dict(artifact_id=o.artifact_id, path=o.path, sha256=o.sha256, integrity=o.integrity)
                for o in attempt.outputs
            ]
        )
        if (
            state.status != "completed"
            or state.current_step_id is not None
            or any(step.status != "complete" for step in state.steps)
            or attempt.status != "succeeded"
            or attempt.error_type is not None
            or attempt.error_message is not None
            or {o.artifact_id: (o.path, o.sha256) for o in attempt.outputs} != expected_outputs
            or len(attempt.outputs) != len(kinds)
            or any(o.integrity != "valid" for o in attempt.outputs)
            or attempt.output_fingerprint != fingerprint
            or base_result.get("outcome") != "succeeded"
            or base_result.get("decision_sha256") != item.ledger[names[-2]].sha256
            or not _completed_success_result_matches(state, base_result.get("result_sha256"))
        ):
            raise service.AuthoringBoundaryError("successful promotion completion evidence differs")
    prior_steps = [s for s in state.steps if s.step_id == "revision.promote"]
    inventory, validation = data["final_inventory"], data["final_validation"]
    if (
        request.job_id != root.name
        or plan.job_id != root.name
        or receipt.job_id != root.name
        or inventory.get("job_id") != root.name
        or validation.get("ok") is not True
        or validation.get("errors") != []
        or inventory.get("blender_version") != "5.0.1"
        or validation.get("runtime", {}).get("blender_version") != inventory.get("blender_version")
        or len(prior_steps) != 1
        or prior_steps[0].input_fingerprint != attempt.input_fingerprint
    ):
        raise service.AuthoringBoundaryError("postpromotion successful native runtime/job differs")
    steps = [s for s in plan.steps if s.step_id == "revision.promote"]
    if len(steps) != 1 or steps[0].parameters.get("trial_id") != item.trial_id:
        raise service.AuthoringBoundaryError("postpromotion workflow step differs")


def validate_reconciled_promotion(
    root, workflow_id, *, plan_sha256, input_fingerprint, output_fingerprint=None
):
    """Expose a separate host audit identity, never a fabricated successful native attempt."""
    from .detail_epoch import parse_detail_epoch

    for path in (root / "authoring_policy/detail_epochs").glob(
        "*/postpromotion_source_amendment.json"
    ):
        item = PostPromotionSourceAmendmentV01.model_validate_json(path.read_bytes())
        if item.workflow_id != workflow_id:
            continue
        model = parse_detail_epoch(service.verify_artifact(root, item.proposal).read_bytes())
        validate_postpromotion_amendment(root, model, item)
        record = root / f"{archive_base(model)}/reconciliation.json"
        value = json.loads(record.read_bytes())
        if (
            value["amendment_sha256"] != service.sha256_file(path)
            or value["plan_sha256"] != plan_sha256
            or value["input_fingerprint"] != input_fingerprint
            or (
                output_fingerprint is not None and value["output_fingerprint"] != output_fingerprint
            )
        ):
            raise service.AuthoringBoundaryError("postpromotion reconciliation binding differs")
        from ..blender_artifacts import stable_json_digest
        from ..orchestration.models import WorkflowAttempt, WorkflowPlan

        def archived(ref, model=model):
            """Use exact checkpoint bytes even after canonical materials are rebuilt."""
            return service.verify_artifact(
                root,
                AuthoringArtifactV01(
                    path=f"{archive_base(model)}/{ref.sha256}.blob", sha256=ref.sha256
                ),
            ).read_bytes()

        plan = WorkflowPlan.model_validate_json(archived(item.proof["plan"]))
        attempt = WorkflowAttempt.model_validate_json(archived(item.proof["failed_attempt"]))
        step = next(s for s in plan.steps if s.step_id == "revision.promote")
        kinds = {
            "revision.promoted_scene_spec": "scene_after",
            "revision.promoted_blend": "final_blend",
            "revision.promoted_inventory": "final_inventory",
            "revision.promoted_validation": "final_validation",
            "revision.promotion_receipt": "receipt",
        }
        expected = [
            dict(path=o.path, sha256=item.proof[kinds[o.artifact_id]].sha256) for o in step.outputs
        ]
        fingerprint = stable_json_digest(
            [
                dict(
                    artifact_id=o.artifact_id,
                    path=o.path,
                    sha256=item.proof[kinds[o.artifact_id]].sha256,
                    integrity="valid",
                )
                for o in step.outputs
            ]
        )
        if (
            value.get("outputs") != expected
            or value.get("output_fingerprint") != fingerprint
            or value.get("input_fingerprint") != attempt.input_fingerprint
            or value.get("recorded_at") != item.recorded_at
            or value.get("native_executed") is not False
            or value.get("failed_attempt_preserved") is not True
            or value.get("human_approval") is not False
            or value.get("kind") != "host_postpromotion_reconciliation"
            or value.get("workflow_id") != workflow_id
        ):
            raise service.AuthoringBoundaryError("postpromotion audit record changed")
        for ref in value["outputs"]:
            service.verify_artifact(root, AuthoringArtifactV01.model_validate(ref))
        return value | service.artifact(root, record).model_dump(mode="json")
    return None


def append_postpromotion_amendment(root, model, item):
    """Archive and finish host snapshots only; no native invocation or policy reservation."""
    from ..blender_artifacts import publish_bytes_create_once
    from ..orchestration import service as workflows
    from ..orchestration.locks import _lock_transition_guard
    from ..orchestration.models import WorkflowAttempt, WorkflowPlan

    with _lock_transition_guard(root / "authoring_policy/reservation.lock"):
        path = root / amendment_path(model)
        if path.exists() and path.read_bytes() != item.model_dump_json(indent=2).encode():
            old = PostPromotionSourceAmendmentV01.model_validate_json(path.read_bytes())
            if old != item:
                raise service.AuthoringBoundaryError("different postpromotion amendment exists")
        if not path.exists():
            validate_postpromotion_amendment(root, model, item, live=True)
        if service.source_digest() != item.source_after:
            raise service.AuthoringBoundaryError("postpromotion runtime differs")
        completed = root / f"{archive_base(model)}/reconciliation.json"
        if path.exists() and completed.exists():
            archived_attempt = WorkflowAttempt.model_validate_json(
                service.verify_artifact(
                    root,
                    AuthoringArtifactV01(
                        path=f"{archive_base(model)}/{item.proof['failed_attempt'].sha256}.blob",
                        sha256=item.proof["failed_attempt"].sha256,
                    ),
                ).read_bytes()
            )
            validate_reconciled_promotion(
                root,
                item.workflow_id,
                plan_sha256=item.proof["plan"].sha256,
                input_fingerprint=archived_attempt.input_fingerprint,
            )
            return service.artifact(root, completed)
        for ref in [*item.ledger.values(), *item.proof.values()]:
            target = root / f"{archive_base(model)}/{ref.sha256}.blob"
            if target.exists():
                service.verify_artifact(
                    root,
                    AuthoringArtifactV01(
                        path=target.relative_to(root).as_posix(), sha256=ref.sha256
                    ),
                )
            else:
                publish_bytes_create_once(target, service.verify_artifact(root, ref).read_bytes())
        validate_postpromotion_amendment(root, model, item)
        plan = WorkflowPlan.model_validate_json(
            service.verify_artifact(root, item.proof["plan"]).read_bytes()
        )
        step = next(s for s in plan.steps if s.step_id == "revision.promote")
        workflows._materialize_step_snapshots(root, step)
        outputs = [workflows._inspect_artifact(root, o, None) for o in step.outputs]
        if any(o.integrity != "valid" for o in outputs):
            raise service.AuthoringBoundaryError("postpromotion snapshots are not valid")
        attempt = WorkflowAttempt.model_validate_json(
            service.verify_artifact(root, item.proof["failed_attempt"]).read_bytes()
        )
        if not path.exists():
            service.publish(path, item)
        record = dict(
            kind="host_postpromotion_reconciliation",
            amendment_sha256=service.sha256_file(path),
            workflow_id=item.workflow_id,
            plan_sha256=item.proof["plan"].sha256,
            input_fingerprint=attempt.input_fingerprint,
            output_fingerprint=workflows._artifact_fingerprint(outputs),
            outputs=[dict(path=o.path, sha256=o.sha256) for o in outputs],
            recorded_at=item.recorded_at,
            native_executed=False,
            failed_attempt_preserved=True,
            human_approval=False,
        )
        destination = root / f"{archive_base(model)}/reconciliation.json"
        if destination.exists():
            if json.loads(destination.read_bytes()) != record:
                raise service.AuthoringBoundaryError("reconciliation changed")
        else:
            service.publish(destination, record)
        return service.artifact(root, destination)


def proven_promoted_native_alias(root, model, name, digest):
    """Recognize only the three native canonical outputs named by the exact promotion receipt."""
    item = source_amendment(root, model)
    if item is None:
        from .normal_promotion_succession import proven_normal_promotion_alias

        return proven_normal_promotion_alias(root, model, name, digest)
    validate_postpromotion_amendment(root, model, item)
    for key in ("final_blend", "final_inventory", "final_validation"):
        ref = item.proof[key]
        if ref.path == name and ref.sha256 == digest:
            return True
    return False


def append_success_promotion_amendment(root, model, item):
    """Archive a completed promotion and publish tested source only; never run or rewrite work."""
    from ..blender_artifacts import publish_bytes_create_once
    from ..orchestration.locks import _lock_transition_guard

    if not isinstance(item, SuccessPromotionSourceAmendmentV01):
        raise service.AuthoringBoundaryError("successful promotion amendment kind required")
    with _lock_transition_guard(root / "authoring_policy/reservation.lock"):
        existing = source_amendment(root, model)
        if existing is not None:
            if existing != item:
                raise service.AuthoringBoundaryError("different promotion amendment exists")
            validate_postpromotion_amendment(root, model, item)
            return service.artifact(root, root / success_amendment_path(model))
        validate_postpromotion_amendment(root, model, item, live=True)
        if service.source_digest() != item.source_after:
            raise service.AuthoringBoundaryError("successful promotion runtime differs")
        for ref in [*item.ledger.values(), *item.proof.values()]:
            target = root / f"{archive_base(model)}/{ref.sha256}.blob"
            if target.exists():
                service.verify_artifact(
                    root,
                    AuthoringArtifactV01(
                        path=target.relative_to(root).as_posix(), sha256=ref.sha256
                    ),
                )
            else:
                publish_bytes_create_once(target, service.verify_artifact(root, ref).read_bytes())
        validate_postpromotion_amendment(root, model, item)
        service.publish(root / success_amendment_path(model), item)
        return service.artifact(root, root / success_amendment_path(model))


def _completed_success_result_matches(state, digest):
    """Accept exact completed state or only the known post-finalization display annotation."""
    from ..blender_artifacts import stable_json_digest

    if stable_json_digest(state.model_dump(mode="json")) == digest:
        return True
    annotation = (
        "Authoring QA is complete. Present actual renders, remaining findings "
        "and exact delivery scope; wait for the user's decision before optimization, "
        "baking, export, package or clean import. "
        "This is not human beauty/package/Activation acceptance."
    )
    display_only = state.next_action == annotation
    prefix = "Authoring policy: "
    suffix = (
        ". Preserve the best candidate and findings. "
        "Do not create additional work after a stop or budget boundary. "
        "Routine correction needs no user quality approval."
    )
    if (
        isinstance(state.next_action, str)
        and state.next_action.startswith(prefix)
        and state.next_action.endswith(suffix)
    ):
        import ast

        try:
            displayed = ast.literal_eval(state.next_action[len(prefix) : -len(suffix)])
            display_only = (
                isinstance(displayed, dict)
                and displayed.get("status") in {"revision_required", "budget_exhausted", "stopped"}
                and displayed.get("current_operation_id") == state.workflow_id
            )
        except (ValueError, SyntaxError):
            display_only = False
    # Display routing is not authority: every machine field must match the paid completion digest.
    return (
        state.status == "completed"
        and state.current_step_id is None
        and bool(state.steps)
        and all(step.status == "complete" for step in state.steps)
        and display_only
        and stable_json_digest(
            state.model_copy(update={"next_action": None}).model_dump(mode="json")
        )
        == digest
    )
