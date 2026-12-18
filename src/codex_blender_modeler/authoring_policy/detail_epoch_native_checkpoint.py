"""One explicit post-native inspection repair, retaining every charged earlier stage."""

from datetime import datetime
from typing import Literal

from pydantic import Field

from . import service
from .epoch_history import EpochHistoryV01, validate_epoch_history
from .models import AuthoringArtifactV01, AuthoringCostV01, Digest, StrictModel
from .supplement import SupplementSourceValidationV01


class DetailEpochSourceRepairV04(StrictModel):
    """Bind one completed-build checkpoint and one extra topology inspection, not a revision."""

    schema_version: Literal["0.4.0"] = "0.4.0"
    kind: Literal["detail_epoch_native_stage_source_repair"] = (
        "detail_epoch_native_stage_source_repair"
    )
    proposal: AuthoringArtifactV01
    activation: AuthoringArtifactV01
    prior_source_repair: AuthoringArtifactV01
    source_before: Digest
    source_after: Digest
    source_validation: AuthoringArtifactV01
    history: EpochHistoryV01
    canonical_scene: AuthoringArtifactV01
    workflow_id: str
    trial_id: str
    stage_proof: dict[str, AuthoringArtifactV01] = Field(min_length=10)
    added_native_allowance: Literal[1] = 1
    added_inventory_allowance: Literal[1] = 1
    added_role_allowance: Literal[0] = 0
    completed_native_stages: Literal[6] = 6
    retained_pending_native_reserve: Literal[10] = 10
    human_approval: Literal[False] = False
    authority_kind: Literal["request_authorized_host_policy"] = "request_authorized_host_policy"
    reason: str = Field(min_length=1)
    recorded_at: str


def native_stage_path(model):
    """Use a new singleton without replacing the pre-native repair."""
    return f"authoring_policy/detail_epochs/{model.epoch_id}/native_stage_source_repair.json"


def snapshot_base(model):
    """Keep all historical bytes in short content-addressed filenames."""
    return f"authoring_policy/detail_epochs/{model.epoch_id}/native_stage_checkpoint/history"


def _snapshot(model, history):
    """Rebind immutable evidence while retaining original logical names."""
    raw = history.model_dump(mode="json")
    raw["files"] = {
        name: dict(path=f"{snapshot_base(model)}/{ref.sha256}.blob", sha256=ref.sha256)
        for name, ref in history.files.items()
    }
    return EpochHistoryV01.model_validate(raw)


def validate_native_stage_repair(root, model, repair, *, live=False):
    """Validate exact source lineage, paid prefix, and six actual completed native stages."""
    from .detail_epoch_prenative_repair import (
        DetailEpochSourceRepairV03,
        pre_native_path,
        validate_pre_native_repair,
    )
    from .detail_epoch_runtime import _activation, epoch_paths

    prior = DetailEpochSourceRepairV03.model_validate_json(
        service.verify_artifact(root, repair.prior_source_repair).read_bytes()
    )
    if (
        model.schema_version != "0.5.0"
        or repair.proposal != service.artifact(root, root / epoch_paths(model)[0])
        or repair.activation != service.artifact(root, root / epoch_paths(model)[1])
        or repair.prior_source_repair.path != pre_native_path(model)
        or repair.source_before != validate_pre_native_repair(root, model, prior)
        or repair.source_before == repair.source_after
        or repair.workflow_id != prior.workflow_id
        or repair.trial_id != prior.trial_id
        or repair.history.ledger_sequence != prior.history.ledger_sequence
        or repair.history.ledger_head_sha256 != prior.history.ledger_head_sha256
        or repair.history.reserved_usage != prior.history.reserved_usage
        or repair.canonical_scene != prior.canonical_scene
        or datetime.fromisoformat(repair.recorded_at).tzinfo is None
    ):
        raise service.AuthoringBoundaryError("native-stage repair identity differs")
    _activation(root, model)
    items = validate_epoch_history(
        root, repair.history if live else _snapshot(model, repair.history)
    )
    paid = items[-1]
    if (
        paid.operation_id != repair.workflow_id
        or paid.action != "revise_structure"
        or paid.cost.native_calls != 16
        or f"authoring_policy/results/{paid.sequence:04d}.json" in repair.history.files
    ):
        raise service.AuthoringBoundaryError("native-stage paid operation changed or closed")
    for name, ref in repair.history.files.items():
        if name.startswith(("authoring_policy/decisions/", "authoring_policy/results/")):
            if service.sha256_file(root / name) != ref.sha256:
                raise service.AuthoringBoundaryError("native-stage historical ledger changed")
    proof = SupplementSourceValidationV01.model_validate_json(
        service.verify_artifact(root, repair.source_validation).read_bytes()
    )
    if (proof.source_before, proof.source_after) != (repair.source_before, repair.source_after):
        raise service.AuthoringBoundaryError("native-stage tested source differs")
    for ref in proof.evidence:
        service.verify_artifact(root, ref)

    def resolve(ref):
        """Retain logical artifact names while resolving exact immutable checkpoint bytes."""
        ref = AuthoringArtifactV01.model_validate(ref)
        if not live:
            ref = AuthoringArtifactV01(
                path=f"{snapshot_base(model)}/{ref.sha256}.blob", sha256=ref.sha256
            )
        return service.verify_artifact(root, ref)

    from ..auto_revision.native_stage_recovery import validate_recorded_native_stage_checkpoint

    validate_recorded_native_stage_checkpoint(
        root,
        {key: ref.model_dump(mode="json") for key, ref in repair.stage_proof.items()},
        workflow_id=repair.workflow_id,
        trial_id=repair.trial_id,
        artifact_resolver=resolve,
    )
    if live:
        from ..auto_revision.native_stage_recovery import validate_native_stage_checkpoint
        from ..config import get_settings
        from .epoch_history import make_epoch_history

        if make_epoch_history(get_settings().repo_root, root) != repair.history:
            raise service.AuthoringBoundaryError("native-stage live history changed")
        actual = validate_native_stage_checkpoint(root, repair.workflow_id, repair.trial_id)
        normalized = {
            key: AuthoringArtifactV01.model_validate(value)
            for key, value in actual.items()
            if isinstance(value, dict)
        }
        if normalized != repair.stage_proof:
            raise service.AuthoringBoundaryError("native-stage actual proof changed")
    return repair.source_after


def validated_native_stage_repair(root, model, workflow_id):
    """Require exact published authority and current runtime before one recovery attempt."""
    repair = DetailEpochSourceRepairV04.model_validate_json(
        (root / native_stage_path(model)).read_bytes()
    )
    validate_native_stage_repair(root, model, repair)
    from .detail_epoch_native_amendment import native_stage_runtime_source

    if repair.workflow_id != workflow_id or service.source_digest() != native_stage_runtime_source(
        root, model, repair
    ):
        raise service.AuthoringBoundaryError("native-stage workflow/runtime differs")
    return repair


def append_native_stage_source_repair(root, model, repair):
    """Publish tested checkpoint once without altering ledger, state, or native output."""
    from ..blender_artifacts import publish_bytes_create_once
    from ..orchestration.locks import _lock_transition_guard

    with _lock_transition_guard(root / "authoring_policy/reservation.lock"):
        path = root / native_stage_path(model)
        if path.exists():
            old = DetailEpochSourceRepairV04.model_validate_json(path.read_bytes())
            if old != repair:
                raise service.AuthoringBoundaryError("different native-stage repair already exists")
            validate_native_stage_repair(root, model, repair)
            return service.artifact(root, path)
        validate_native_stage_repair(root, model, repair, live=True)
        if service.source_digest() != repair.source_after:
            raise service.AuthoringBoundaryError("native-stage tested runtime differs")
        for ref in [
            *repair.history.files.values(),
            *repair.stage_proof.values(),
            repair.canonical_scene,
        ]:
            publish_bytes_create_once(
                root / f"{snapshot_base(model)}/{ref.sha256}.blob",
                service.verify_artifact(root, ref).read_bytes(),
            )
        validate_native_stage_repair(root, model, repair)
        service.publish(path, repair)
        return service.artifact(root, path)


def reserve_topology_reinspection(root, model, workflow_id):
    """Charge exactly one extra inspection before execution; no repeated reservation/refund."""
    repair = validated_native_stage_repair(root, model, workflow_id)
    return service.reserve(
        root,
        operation_id=workflow_id + ".topology_reinspection",
        action="inspect_topology_recovery",
        target_sha256=service.sha256_file(root / native_stage_path(model)),
        current_source_sha256=repair.canonical_scene.sha256,
        reason="One actual missing polygon_topology inspection; six native stages retained.",
        cost=AuthoringCostV01(inventory=1, native_calls=1),
    )


def validate_topology_decision(root, model, item):
    """Reprice the exact one-shot recovery record without treating it as a new revision."""
    repair = DetailEpochSourceRepairV04.model_validate_json(
        (root / native_stage_path(model)).read_bytes()
    )
    validate_native_stage_repair(root, model, repair)
    artifact = service.artifact(root, root / native_stage_path(model))
    from .detail_epoch_native_amendment import native_stage_runtime_source

    if (
        item.schema_version != "0.7.0"
        or item.action != "inspect_topology_recovery"
        or item.epoch_role != "structural_detail"
        or item.native_stage_repair != artifact
        or item.sequence != repair.history.ledger_sequence + 1
        or item.operation_id != repair.workflow_id + ".topology_reinspection"
        or item.target_sha256 != artifact.sha256
        or item.current_source_sha256 != repair.canonical_scene.sha256
        or item.source_sha256 != native_stage_runtime_source(root, model, repair)
        or item.epoch != repair.proposal
        or item.cost != AuthoringCostV01(inventory=1, native_calls=1)
        or item.strategy_switch
    ):
        raise service.AuthoringBoundaryError("topology recovery decision exceeds checkpoint")
