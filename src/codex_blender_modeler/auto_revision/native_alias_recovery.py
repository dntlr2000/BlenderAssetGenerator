"""One source-only continuation after the staged proposal alias rejected reservation."""

import json

from ..authoring_policy import service
from ..orchestration.models import WorkflowAttempt, WorkflowState
from ..workspace import sha256_file
from .pre_native_recovery import _artifact


def validate_recorded_native_alias_failure(
    root, proof, *, workflow_id, trial_id, artifact_resolver=None
):
    """Validate archived failure-three and original permit without granting execution."""
    proof = {
        k: v.model_dump(mode="json") if hasattr(v, "model_dump") else v for k, v in proof.items()
    }

    def read(key):
        """Resolve exact historical bytes, never mutable state substitutions."""
        ref = proof[key]
        path = artifact_resolver(ref) if artifact_resolver else service.contained(root, ref["path"])
        if sha256_file(path) != ref["sha256"]:
            raise ValueError("native alias recorded evidence changed")
        return path.read_bytes()

    permit = json.loads(read("permit"))
    repair = json.loads(read("repair"))
    state = WorkflowState.model_validate_json(read("state"))
    failed = WorkflowAttempt.model_validate_json(read("failed_attempt"))
    step = next(s for s in state.steps if s.step_id == "revision.evaluate")
    original = permit["proof"]
    if (
        permit.get("expected_attempt_ordinal") != 3
        or permit.get("additional_native_calls") != 1
        or permit.get("human_approval") is not False
        or permit.get("refund_granted") is not False
        or permit.get("source_repair") != proof["repair"]
        or repair["workflow_id"] != workflow_id
        or repair["trial_id"] != trial_id
        or {k: v for k, v in original.items() if isinstance(v, dict)} != repair["stage_proof"]
        or state.workflow_id != workflow_id
        or state.job_id != root.name
        or state.status != "failed"
        or state.current_step_id != "revision.evaluate"
        or step.status != "failed"
        or step.attempt_count != 3
        or failed.workflow_id != workflow_id
        or failed.job_id != root.name
        or failed.step_id != "revision.evaluate"
        or failed.status != "failed"
        or not failed.attempt_id.startswith("attempt-0003-")
        or failed.plan_sha256 != original["plan"]["sha256"]
        or state.plan_sha256 != failed.plan_sha256
        or state.request_sha256 != original["request"]["sha256"]
        or failed.input_fingerprint != step.input_fingerprint
        or failed.outputs
        or failed.output_fingerprint is not None
        or failed.completed_at is None
        or failed.error_type != "AuthoringBoundaryError"
        or failed.error_message != "topology recovery decision exceeds checkpoint"
    ):
        raise ValueError("native alias failure is not exact uncharged reservation rejection")
    request = json.loads(read("request"))
    selected = request["authoring_detail_epoch"]
    canonical = repair["proposal"]
    if selected["sha256"] != canonical["sha256"] or selected["path"] == canonical["path"]:
        raise ValueError("native alias failure lacks staged/canonical exact-hash alias")
    read("selected_epoch")
    read("canonical_epoch")
    if proof["selected_epoch"] != {k: selected[k] for k in ("path", "sha256")} or (
        proof["canonical_epoch"] != canonical
    ):
        raise ValueError("native alias proposal evidence differs")
    return original


def validate_native_alias_failure(root, workflow_id, trial_id, *, allow_running_attempt=False):
    """Prove failure-three charged nothing and preserved all six native stage outputs."""
    from .native_stage_recovery import TRIAL_ARTIFACTS, TRIAL_FILES

    wr = service.contained(root, f"workflows/{workflow_id}")
    permit_path = wr / "authoring_recovery/native_stage_evaluate.json"
    permit = json.loads(permit_path.read_bytes())
    repair_path = service.contained(root, permit["source_repair"]["path"])
    repair = json.loads(repair_path.read_bytes())
    original = permit["proof"]
    trial = service.contained(root, f"qa/candidate_reviews/{trial_id}")
    paths = list(trial.rglob("*"))
    if (
        any(p.is_symlink() or p.is_junction() for p in paths)
        or ({p.relative_to(trial).as_posix() for p in paths if p.is_file()} != TRIAL_FILES)
        or {p.relative_to(trial).as_posix() for p in paths if p.is_dir()}
        != {"baseline", "candidate", "baseline/build", "candidate/build"}
    ):
        raise ValueError("native alias checkpoint acquired unknown/native outputs")
    for key, relative in TRIAL_ARTIFACTS.items():
        if _artifact(root, trial / relative) != original[key]:
            raise ValueError("native alias completed stage changed")
    for key in (
        "canonical",
        "plan",
        "request",
        "binding",
        "reservation",
        "revision_plan",
        "epoch",
        "first_failed_attempt",
        "failed_attempt",
    ):
        service.verify_artifact(root, service.AuthoringArtifactV01.model_validate(original[key]))
    sequence = repair["history"]["ledger_sequence"]
    decisions = sorted((root / "authoring_policy/decisions").glob("*.json"))
    if (
        len(decisions) != sequence
        or sha256_file(decisions[-1]) != repair["history"]["ledger_head_sha256"]
    ):
        raise ValueError("native alias inspection was charged or ledger changed")
    if (root / f"authoring_policy/results/{sequence:04d}.json").exists() or (
        permit_path.with_name("native_stage_evaluate_started.json").exists()
    ):
        raise ValueError("native alias original operation closed or inspection started")
    attempts = sorted((wr / "attempts/revision.evaluate").glob("*.json"))
    if set((wr / "attempts").rglob("*.json")) != set(attempts) or len(attempts) not in (
        {3, 4} if allow_running_attempt else {3}
    ):
        raise ValueError("native alias attempt prefix differs")
    third = WorkflowAttempt.model_validate_json(attempts[2].read_bytes())
    if [_artifact(root, p) for p in attempts[:2]] != [
        original["first_failed_attempt"],
        original["failed_attempt"],
    ]:
        raise ValueError("native alias earlier attempts changed")
    if len(attempts) == 4:
        fourth = WorkflowAttempt.model_validate_json(attempts[3].read_bytes())
        if (
            fourth.status != "running"
            or not fourth.attempt_id.startswith("attempt-0004-")
            or fourth.workflow_id != workflow_id
            or fourth.job_id != root.name
            or fourth.step_id != third.step_id
            or fourth.plan_sha256 != third.plan_sha256
            or fourth.input_fingerprint != third.input_fingerprint
            or fourth.outputs
            or fourth.output_fingerprint is not None
        ):
            raise ValueError("native alias requires exact fourth running attempt")
    request = json.loads((wr / "request.json").read_bytes())
    refs = dict(
        permit=permit_path,
        repair=repair_path,
        state=wr / "state.json",
        failed_attempt=attempts[2],
        request=wr / "request.json",
        selected_epoch=service.contained(root, request["authoring_detail_epoch"]["path"]),
        canonical_epoch=service.contained(root, repair["proposal"]["path"]),
    )
    proof = {key: _artifact(root, path) for key, path in refs.items()}
    validate_recorded_native_alias_failure(root, proof, workflow_id=workflow_id, trial_id=trial_id)
    return proof


def amended_stage_proof(root, workflow_id, trial_id, *, allow_running_attempt=False):
    """Return the original paid-stage proof only under a validated zero-budget amendment."""
    from ..authoring_policy.detail_epoch_native_amendment import validated_native_alias_amendment
    from ..authoring_policy.detail_epoch_native_checkpoint import snapshot_base
    from ..authoring_policy.detail_epoch_runtime import active_context
    from .native_stage_recovery import validate_recorded_native_stage_checkpoint

    current = active_context(root)
    if current is None or current.role != "structural_detail" or current.workflow_id != workflow_id:
        raise ValueError("native alias continuation requires exact structural context")
    amendment = validated_native_alias_amendment(root, current.model, workflow_id)
    live = validate_native_alias_failure(
        root, workflow_id, trial_id, allow_running_attempt=allow_running_attempt
    )
    if live != {k: v.model_dump(mode="json") for k, v in amendment.alias_failure_proof.items()}:
        raise ValueError("native alias live evidence differs from amendment")
    permit = json.loads(service.contained(root, live["permit"]["path"]).read_bytes())
    proof = permit["proof"]
    # Only the old failed-two state moved to its previously published immutable checkpoint.
    proof["state"] = dict(
        path=f"{snapshot_base(current.model)}/{proof['state']['sha256']}.blob",
        sha256=proof["state"]["sha256"],
    )
    validate_recorded_native_stage_checkpoint(
        root, proof, workflow_id=workflow_id, trial_id=trial_id
    )
    return proof


def alias_permit_payload(root, workflow_id, trial_id, *, allow_running_attempt=False):
    """Bind a new fourth-attempt permit to the amendment, retaining the old permit bytes."""
    from ..authoring_policy.detail_epoch_native_amendment import amendment_path
    from ..authoring_policy.detail_epoch_runtime import active_context

    proof = amended_stage_proof(
        root, workflow_id, trial_id, allow_running_attempt=allow_running_attempt
    )
    model = active_context(root).model
    return dict(
        schema_version="0.2.0",
        proof=proof,
        amendment=_artifact(root, root / amendment_path(model)),
        prior_permit=_artifact(
            root, root / f"workflows/{workflow_id}/authoring_recovery/native_stage_evaluate.json"
        ),
        expected_attempt_ordinal=4,
        additional_native_calls=1,
        added_native_allowance=0,
        refund_granted=False,
        human_approval=False,
    )


def prepare_native_alias_retry(root, workflow_root, step, fingerprint):
    """Issue one fourth-attempt permit after an exact uncharged alias-validation failure."""
    from ..authoring_policy.detail_epoch_native_amendment import amendment_path
    from ..authoring_policy.detail_epoch_runtime import active_context

    current = active_context(root)
    if (
        current is None
        or step.step_id != "revision.evaluate"
        or (step.tool_name != "evaluate_candidate_revision")
        or not (root / amendment_path(current.model)).is_file()
    ):
        return False
    payload = alias_permit_payload(root, workflow_root.name, step.parameters["trial_id"])
    state = WorkflowState.model_validate_json((workflow_root / "state.json").read_bytes())
    if next(s for s in state.steps if s.step_id == step.step_id).input_fingerprint != fingerprint:
        raise ValueError("native alias retry fingerprint changed")
    service.publish(workflow_root / "authoring_recovery/native_stage_alias_evaluate.json", payload)
    return True
