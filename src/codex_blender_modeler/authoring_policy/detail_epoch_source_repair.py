"""Single append-only source repair before an activated epoch consumes any reserve."""

from typing import Literal

from . import service
from .models import AuthoringArtifactV01, Digest, StrictModel
from .supplement import SupplementSourceValidationV01


class DetailEpochSourceRepairV01(StrictModel):
    """Bind an unchanged activated scope to a verified runtime bugfix, never new budget."""

    schema_version: Literal["0.1.0"] = "0.1.0"
    kind: Literal["detail_epoch_zero_consumption_source_repair"] = (
        "detail_epoch_zero_consumption_source_repair"
    )
    proposal: AuthoringArtifactV01
    activation: AuthoringArtifactV01
    source_before: Digest
    source_after: Digest
    source_validation: AuthoringArtifactV01
    ledger_sequence: int
    ledger_head_sha256: Digest
    epoch_native_consumed: Literal[0] = 0
    scope_and_limits_unchanged: Literal[True] = True
    authority_kind: Literal["request_authorized_host_policy"] = "request_authorized_host_policy"
    human_approval: Literal[False] = False
    reason: str
    recorded_at: str


def repair_path(model):
    """Keep one immutable repair alongside, not in place of, the original activation."""
    return f"authoring_policy/detail_epochs/{model.epoch_id}/source_repair.json"


def validate_repair(root, model, repair, *, require_unused=False):
    """Rehash exact activation, old prefix and tested sources; no history reclassification."""
    from datetime import datetime

    from .detail_epoch import parse_detail_epoch
    from .detail_epoch_runtime import _activation, _snapshot_history, epoch_paths
    from .epoch_history import validate_epoch_history

    if parse_detail_epoch((root / epoch_paths(model)[0]).read_bytes()) != model:
        raise service.AuthoringBoundaryError("epoch repair model differs from immutable proposal")
    _activation(root, model)
    validate_epoch_history(root, _snapshot_history(root, model))
    if (
        repair.proposal != service.artifact(root, root / epoch_paths(model)[0])
        or repair.activation != service.artifact(root, root / epoch_paths(model)[1])
        or repair.source_before != model.proposed_source_sha256
        or repair.source_after == repair.source_before
        or repair.ledger_sequence != model.history.ledger_sequence
        or repair.ledger_head_sha256 != model.history.ledger_head_sha256
        or not repair.reason.strip()
        or datetime.fromisoformat(repair.recorded_at).tzinfo is None
    ):
        raise service.AuthoringBoundaryError("epoch repair identity/prefix/source differs")
    for name, item in model.history.files.items():
        if name.startswith("authoring_policy/"):
            service.verify_artifact(root, item)
            if service.sha256_file(service.contained(root, name)) != item.sha256:
                raise service.AuthoringBoundaryError("epoch repair historical prefix changed")
    proof = SupplementSourceValidationV01.model_validate_json(
        service.verify_artifact(root, repair.source_validation).read_bytes()
    )
    if (proof.source_before, proof.source_after) != (repair.source_before, repair.source_after):
        raise service.AuthoringBoundaryError("epoch repair source evidence differs")
    for item in proof.evidence:
        service.verify_artifact(root, item)
    if require_unused:
        # A source repair is not a way to finalize an already-invalid activation.
        for item in [
            model.reference,
            model.mandate,
            model.parent_proposal,
            model.parent_activation,
            model.parent_outcome,
            *model.findings,
        ]:
            service.verify_artifact(root, item)
        original_proof = SupplementSourceValidationV01.model_validate_json(
            service.verify_artifact(root, model.source_validation).read_bytes()
        )
        if (original_proof.source_before, original_proof.source_after) != (
            model.source_before,
            model.proposed_source_sha256,
        ):
            raise service.AuthoringBoundaryError("epoch original source proof differs")
        for item in original_proof.evidence:
            service.verify_artifact(root, item)
        if (
            len(list((root / "authoring_policy/decisions").glob("*.json")))
            != repair.ledger_sequence
        ):
            raise service.AuthoringBoundaryError("epoch source repair requires zero reservations")
        if service.sha256_file(root / "analysis/scene_spec.json") != model.baseline_scene.sha256:
            raise service.AuthoringBoundaryError("epoch source repair baseline changed")
        patch = model.appearance_metadata_append
        if patch is not None:
            service.verify_artifact(root, patch.baseline_modeling_plan)
            service.verify_artifact(root, patch.candidate_modeling_plan)
    return repair.source_after


def initial_effective_source(root, model):
    """Resolve only the exact explicit append-only repair, otherwise retain old semantics."""
    path = root / repair_path(model)
    if not path.exists():
        return model.proposed_source_sha256
    repair = DetailEpochSourceRepairV01.model_validate_json(path.read_bytes())
    return validate_repair(root, model, repair)


def base_effective_source(root, model):
    """Resolve the separate completed-UV repair without modifying V01 meaning."""
    from .postpromotion_reconciliation import (
        source_amendment,
        validate_postpromotion_amendment,
    )

    terminal = source_amendment(root, model)
    if terminal is not None:
        return validate_postpromotion_amendment(root, model, terminal)
    from .detail_epoch_native_checkpoint import (
        DetailEpochSourceRepairV04,
        native_stage_path,
        validate_native_stage_repair,
    )

    post = root / native_stage_path(model)
    if post.exists():
        repaired = DetailEpochSourceRepairV04.model_validate_json(post.read_bytes())
        validate_native_stage_repair(root, model, repaired)
        from .detail_epoch_native_amendment import native_stage_runtime_source

        return native_stage_runtime_source(root, model, repaired)
    from .detail_epoch_prenative_repair import (
        DetailEpochSourceRepairV03,
        pre_native_path,
        validate_pre_native_repair,
    )

    pre = root / pre_native_path(model)
    if pre.exists():
        return validate_pre_native_repair(
            root, model, DetailEpochSourceRepairV03.model_validate_json(pre.read_bytes())
        )
    from .detail_epoch_checkpoint_repair import (
        DetailEpochSourceRepairV02,
        checkpoint_path,
        validate_checkpoint_repair,
    )

    path = root / checkpoint_path(model)
    if path.exists():
        repair = DetailEpochSourceRepairV02.model_validate_json(path.read_bytes())
        return validate_checkpoint_repair(root, model, repair)
    return initial_effective_source(root, model)


def base_decision_source(root, model, sequence):
    """Keep paid pre-checkpoint source immutable; only later decisions use repaired source."""
    from .postpromotion_reconciliation import (
        source_amendment,
        validate_postpromotion_amendment,
    )

    amendment = source_amendment(root, model)
    if amendment is not None:
        validate_postpromotion_amendment(root, model, amendment)
        return (
            amendment.source_before
            if sequence <= amendment.ledger_sequence
            else amendment.source_after
        )
    from .detail_epoch_native_checkpoint import (
        DetailEpochSourceRepairV04,
        native_stage_path,
        validate_native_stage_repair,
    )

    post = root / native_stage_path(model)
    if post.exists():
        repaired = DetailEpochSourceRepairV04.model_validate_json(post.read_bytes())
        validate_native_stage_repair(root, model, repaired)
        if sequence > repaired.history.ledger_sequence:
            from .detail_epoch_native_amendment import native_stage_runtime_source

            return native_stage_runtime_source(root, model, repaired)
        # Earlier decisions retain their prior V03 source chain, never V04 source_before blindly.
    from .detail_epoch_prenative_repair import (
        DetailEpochSourceRepairV03,
        pre_native_path,
        validate_pre_native_repair,
    )

    pre = root / pre_native_path(model)
    if pre.exists():
        repair = DetailEpochSourceRepairV03.model_validate_json(pre.read_bytes())
        validate_pre_native_repair(root, model, repair)
        return (
            repair.source_before
            if sequence <= repair.history.ledger_sequence
            else repair.source_after
        )
    from .detail_epoch_checkpoint_repair import (
        DetailEpochSourceRepairV02,
        checkpoint_path,
        validate_checkpoint_repair,
    )

    path = root / checkpoint_path(model)
    if path.exists():
        repair = DetailEpochSourceRepairV02.model_validate_json(path.read_bytes())
        validate_checkpoint_repair(root, model, repair)
        return (
            repair.source_before
            if sequence <= repair.history.ledger_sequence
            else repair.source_after
        )
    return initial_effective_source(root, model)


def append_source_repair(root, model, repair):
    """Publish once under the reservation lock; idempotent exact retry never renews reserve."""
    from ..orchestration.locks import _lock_transition_guard

    with _lock_transition_guard(root / "authoring_policy/reservation.lock"):
        path = root / repair_path(model)
        if path.exists():
            existing = DetailEpochSourceRepairV01.model_validate_json(path.read_bytes())
            if existing != repair:
                raise service.AuthoringBoundaryError("epoch already has another source repair")
            validate_repair(root, model, repair)
            return service.artifact(root, path)
        validate_repair(root, model, repair, require_unused=True)
        if service.source_digest() != repair.source_after:
            raise service.AuthoringBoundaryError(
                "epoch repair runtime does not match tested source"
            )
        service.publish(path, repair)
        return service.artifact(root, path)


def effective_source(root, model):
    """Resolve exact prebinding or material checkpoints after earlier source companions."""
    from .prebinding_source_successor import load_successor, validate_successor

    successor = load_successor(root, model)
    if successor is not None:
        return validate_successor(root, model, successor)
    from .material_source_repair import load_repair, validate_material_source_repair

    repair = load_repair(root, model)
    if repair is not None:
        return validate_material_source_repair(root, model, repair)
    return base_effective_source(root, model)


def decision_source(root, model, sequence):
    """Preserve every paid pre-repair source and bind only later decisions to tested source."""
    from .prebinding_source_successor import load_successor, validate_successor

    successor = load_successor(root, model)
    if successor is not None:
        validate_successor(root, model, successor)
        if sequence > successor.ledger_sequence:
            return successor.source_after
    from .material_source_repair import load_repair, validate_material_source_repair

    repair = load_repair(root, model)
    if repair is not None:
        validate_material_source_repair(root, model, repair)
        if sequence > repair.ledger_sequence:
            return repair.source_after
    return base_decision_source(root, model, sequence)
