"""Exact paid-but-pre-native source checkpoint; no retry quota, refund or epoch renewal."""

from datetime import datetime
from typing import Literal

from pydantic import Field

from . import service
from .epoch_history import EpochHistoryV01, validate_epoch_history
from .models import AuthoringArtifactV01, Digest, StrictModel
from .supplement import SupplementSourceValidationV01


class DetailEpochSourceRepairV03(StrictModel):
    """Rebind executable source after one proven dependency failure before any native call."""

    schema_version: Literal["0.3.0"] = "0.3.0"
    kind: Literal["detail_epoch_pre_native_source_repair"] = "detail_epoch_pre_native_source_repair"
    proposal: AuthoringArtifactV01
    activation: AuthoringArtifactV01
    source_before: Digest
    source_after: Digest
    source_validation: AuthoringArtifactV01
    history: EpochHistoryV01
    canonical_scene: AuthoringArtifactV01
    workflow_id: str
    trial_id: str
    input_fingerprint: Digest
    revision_plan: AuthoringArtifactV01
    pre_native_proof: dict[str, AuthoringArtifactV01] = Field(min_length=5)
    added_native_allowance: Literal[0] = 0
    added_role_allowance: Literal[0] = 0
    human_approval: Literal[False] = False
    authority_kind: Literal["request_authorized_host_policy"] = "request_authorized_host_policy"
    reason: str = Field(min_length=1)
    recorded_at: str


def pre_native_path(model):
    """Keep a distinct create-once companion; V01/V02 retain their original meanings."""
    return f"authoring_policy/detail_epochs/{model.epoch_id}/pre_native_source_repair.json"


def snapshot_base(model):
    """Keep checkpoint byte names short enough for Windows without mutable aliases."""
    return f"authoring_policy/detail_epochs/{model.epoch_id}/pre_native_checkpoint/history"


def _snapshot(root, model, history):
    """Rebind a full exact immutable prefix without changing original path keys."""
    raw = history.model_dump(mode="json")
    raw["files"] = {
        name: dict(path=f"{snapshot_base(model)}/{item.sha256}.blob", sha256=item.sha256)
        for name, item in history.files.items()
    }
    return EpochHistoryV01.model_validate(raw)


def _validate_recorded_proof(root, model, repair, *, live):
    """Reconstruct the immutable failed prefix instead of trusting a no-native boolean."""
    import json

    from ..auto_revision.pre_native_recovery import _missing_path
    from ..models import SceneSpec
    from ..orchestration.models import WorkflowAttempt, WorkflowPlan, WorkflowRequest, WorkflowState
    from ..revision import preview_revision_plan

    expected = {
        "state",
        "plan",
        "request",
        "binding",
        "reservation",
        "failed_attempt",
        "revision_plan",
        "baseline",
        "candidate",
        "repaired_dependency",
    }
    if set(repair.pre_native_proof) != expected:
        raise service.AuthoringBoundaryError("pre-native proof key set differs")

    def path(key):
        """Read a live byte or its exact content-addressed immutable checkpoint copy."""
        ref = repair.pre_native_proof[key]
        if not live:
            ref = AuthoringArtifactV01(
                path=f"{snapshot_base(model)}/{ref.sha256}.blob", sha256=ref.sha256
            )
        return service.verify_artifact(root, ref)

    state = WorkflowState.model_validate_json(path("state").read_bytes())
    plan = WorkflowPlan.model_validate_json(path("plan").read_bytes())
    request = WorkflowRequest.model_validate_json(path("request").read_bytes())
    attempt = WorkflowAttempt.model_validate_json(path("failed_attempt").read_bytes())
    paid = service.parse_decision(path("reservation").read_bytes())
    binding = json.loads(path("binding").read_bytes())
    current = next((item for item in state.steps if item.step_id == "revision.evaluate"), None)
    steps = [item for item in plan.steps if item.step_id == "revision.evaluate"]
    if (
        state.workflow_id != repair.workflow_id
        or state.job_id != root.name
        or state.status != "failed"
        or state.current_step_id != "revision.evaluate"
        or state.plan_sha256 != repair.pre_native_proof["plan"].sha256
        or state.request_sha256 != repair.pre_native_proof["request"].sha256
        or plan.request_sha256 != state.request_sha256
        or plan.workflow_id != state.workflow_id
        or request.workflow_id != state.workflow_id
        or plan.job_id != root.name
        or request.job_id != root.name
        or current is None
        or current.status != "failed"
        or current.attempt_count != 1
        or current.input_fingerprint != repair.input_fingerprint
        or len(steps) != 1
        or steps[0].tool_name != "evaluate_candidate_revision"
        or steps[0].parameters.get("trial_id") != repair.trial_id
        or steps[0].parameters.get("revision_plan_path") != repair.revision_plan.path
        or repair.pre_native_proof["revision_plan"] != repair.revision_plan
        or attempt.workflow_id != state.workflow_id
        or attempt.plan_sha256 != state.plan_sha256
        or attempt.step_id != "revision.evaluate"
        or attempt.status != "failed"
        or not attempt.attempt_id.startswith("attempt-0001-")
        or attempt.outputs
        or attempt.error_type != "FileNotFoundError"
        or attempt.reason_code != "host_failure"
        or attempt.output_fingerprint is not None
        or attempt.completed_at is None
        or attempt.input_fingerprint != repair.input_fingerprint
        or paid.sequence != repair.history.ledger_sequence
        or paid.epoch != repair.proposal
        or paid.target_sha256 != state.plan_sha256
        or paid.operation_id != state.workflow_id
        or binding.get("reservation_sha256") != repair.pre_native_proof["reservation"].sha256
        or binding.get("human_approval") is not False
        or repair.pre_native_proof["baseline"].sha256 != model.baseline_scene.sha256
        or _missing_path(attempt.error_message)
        != service.contained(root, repair.pre_native_proof["repaired_dependency"].path)
    ):
        raise service.AuthoringBoundaryError("recorded pre-native workflow proof differs")
    candidate, _ = preview_revision_plan(
        scene_spec_path=path("baseline"), plan_path=path("revision_plan")
    )
    if candidate != SceneSpec.model_validate_json(path("candidate").read_bytes()):
        raise service.AuthoringBoundaryError(
            "recorded pre-native candidate differs from authored plan"
        )


def validate_pre_native_repair(root, model, repair, *, live=False):
    """Verify one charged pending operation and immutable no-native evidence, never add capacity."""
    from .detail_epoch_runtime import _activation, epoch_paths
    from .detail_epoch_source_repair import initial_effective_source

    if (
        model.schema_version != "0.5.0"
        or repair.proposal != service.artifact(root, root / epoch_paths(model)[0])
        or repair.activation != service.artifact(root, root / epoch_paths(model)[1])
        or repair.source_before != initial_effective_source(root, model)
        or repair.source_before == repair.source_after
        or repair.canonical_scene.path != "analysis/scene_spec.json"
        or repair.canonical_scene.sha256 != model.baseline_scene.sha256
        or repair.history.job_id != root.name
        or repair.history.ledger_sequence != model.history.ledger_sequence + 1
        or datetime.fromisoformat(repair.recorded_at).tzinfo is None
    ):
        raise service.AuthoringBoundaryError("pre-native source repair identity differs")
    _activation(root, model)
    history = repair.history if live else _snapshot(root, model, repair.history)
    items = validate_epoch_history(root, history)
    paid = items[-1]
    if (
        paid.schema_version != "0.6.0"
        or paid.action != "revise_structure"
        or paid.epoch != repair.proposal
        or paid.epoch_role != "structural_detail"
        or paid.operation_id != repair.workflow_id
        or paid.source_sha256 != repair.source_before
        or f"authoring_policy/results/{paid.sequence:04d}.json" in history.files
    ):
        raise service.AuthoringBoundaryError(
            "pre-native checkpoint is not its one pending paid operation"
        )
    for name, item in history.files.items():
        if (
            name.startswith(("authoring_policy/decisions/", "authoring_policy/results/"))
            and service.sha256_file(root / name) != item.sha256
        ):
            raise service.AuthoringBoundaryError("pre-native charged prefix changed")
    validation = SupplementSourceValidationV01.model_validate_json(
        service.verify_artifact(root, repair.source_validation).read_bytes()
    )
    if (validation.source_before, validation.source_after) != (
        repair.source_before,
        repair.source_after,
    ):
        raise service.AuthoringBoundaryError("pre-native source tests differ")
    for item in validation.evidence:
        service.verify_artifact(root, item)
    for item in [repair.canonical_scene, repair.revision_plan, *repair.pre_native_proof.values()]:
        ref = (
            item
            if live
            else AuthoringArtifactV01(
                path=f"{snapshot_base(model)}/{item.sha256}.blob", sha256=item.sha256
            )
        )
        service.verify_artifact(root, ref)
    if live:
        from ..auto_revision.pre_native_recovery import validate_pre_native_trial
        from ..config import get_settings
        from .epoch_history import make_epoch_history

        if make_epoch_history(get_settings().repo_root, root) != repair.history:
            raise service.AuthoringBoundaryError("pre-native live history changed")
        observed = validate_pre_native_trial(
            root,
            repair.workflow_id,
            repair.trial_id,
            repair.input_fingerprint,
            service.verify_artifact(root, repair.revision_plan),
        )
        normalized = {
            key: AuthoringArtifactV01.model_validate(value)
            for key, value in observed.items()
            if isinstance(value, dict)
        }
        if normalized != repair.pre_native_proof:
            raise service.AuthoringBoundaryError(
                "pre-native proof differs from actual failed attempt"
            )
    return repair.source_after


def validated_pre_native_repair(root, model, workflow_id):
    """Expose exact published checkpoint identity to the separately single-use resume guard."""
    repair = DetailEpochSourceRepairV03.model_validate_json(
        (root / pre_native_path(model)).read_bytes()
    )
    validate_pre_native_repair(root, model, repair)
    if repair.workflow_id != workflow_id or service.source_digest() != repair.source_after:
        raise service.AuthoringBoundaryError("pre-native resume source/workflow differs")
    return repair


def append_pre_native_source_repair(root, model, repair):
    """Snapshot and publish once under the reservation lock; no decision/state/native mutation."""
    from ..blender_artifacts import publish_bytes_create_once
    from ..orchestration.locks import _lock_transition_guard

    with _lock_transition_guard(root / "authoring_policy/reservation.lock"):
        path = root / pre_native_path(model)
        if path.exists():
            existing = DetailEpochSourceRepairV03.model_validate_json(path.read_bytes())
            if existing != repair:
                raise service.AuthoringBoundaryError("different pre-native checkpoint exists")
            validate_pre_native_repair(root, model, repair)
            return service.artifact(root, path)
        validate_pre_native_repair(root, model, repair, live=True)
        if service.source_digest() != repair.source_after:
            raise service.AuthoringBoundaryError("pre-native runtime differs from tested source")
        refs = [
            *repair.history.files.values(),
            repair.canonical_scene,
            repair.revision_plan,
            *repair.pre_native_proof.values(),
        ]
        for item in refs:
            publish_bytes_create_once(
                root / f"{snapshot_base(model)}/{item.sha256}.blob",
                service.verify_artifact(root, item).read_bytes(),
            )
        validate_pre_native_repair(root, model, repair)
        service.publish(path, repair)
        return service.artifact(root, path)
