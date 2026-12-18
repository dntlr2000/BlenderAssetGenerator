"""One source-only amendment for exact pre-reservation proposal-path mismatch."""

from datetime import datetime
from typing import Literal

from pydantic import Field

from . import service
from .epoch_history import EpochHistoryV01, validate_epoch_history
from .models import AuthoringArtifactV01, Digest, StrictModel
from .supplement import SupplementSourceValidationV01


class NativeAliasSourceAmendmentV01(StrictModel):
    """Preserve V04, all attempts and the same one-inspection allowance after an identity bug."""

    schema_version: Literal["0.1.0"] = "0.1.0"
    kind: Literal["native_alias_source_amendment"] = "native_alias_source_amendment"
    native_checkpoint: AuthoringArtifactV01
    proposal: AuthoringArtifactV01
    source_before: Digest
    source_after: Digest
    source_validation: AuthoringArtifactV01
    workflow_id: str
    trial_id: str
    history: EpochHistoryV01
    alias_failure_proof: dict[str, AuthoringArtifactV01] = Field(min_length=5)
    added_native_allowance: Literal[0] = 0
    added_role_allowance: Literal[0] = 0
    human_approval: Literal[False] = False
    authority_kind: Literal["request_authorized_host_policy"] = "request_authorized_host_policy"
    reason: str = Field(min_length=1)
    recorded_at: str


def amendment_path(model):
    """Store a create-once companion without replacing the native checkpoint."""
    return f"authoring_policy/detail_epochs/{model.epoch_id}/native_alias_source_amendment.json"


def snapshot_base(model):
    """Use exact hash filenames rather than nested paths that exceed Windows limits."""
    return f"authoring_policy/detail_epochs/{model.epoch_id}/native_alias_checkpoint/history"


def _snapshot(model, history):
    """Preserve logical names while selecting only exact immutable bytes."""
    raw = history.model_dump(mode="json")
    raw["files"] = {
        name: dict(path=f"{snapshot_base(model)}/{ref.sha256}.blob", sha256=ref.sha256)
        for name, ref in history.files.items()
    }
    return EpochHistoryV01.model_validate(raw)


def validate_native_alias_amendment(root, model, amendment, *, live=False):
    """Bind a source fix to the same unused inspection, with all paid history unchanged."""
    from .detail_epoch_native_checkpoint import (
        DetailEpochSourceRepairV04,
        native_stage_path,
        validate_native_stage_repair,
    )

    checkpoint = DetailEpochSourceRepairV04.model_validate_json(
        service.verify_artifact(root, amendment.native_checkpoint).read_bytes()
    )
    if (
        amendment.native_checkpoint.path != native_stage_path(model)
        or amendment.proposal != checkpoint.proposal
        or amendment.source_before != validate_native_stage_repair(root, model, checkpoint)
        or amendment.source_after == amendment.source_before
        or amendment.workflow_id != checkpoint.workflow_id
        or amendment.trial_id != checkpoint.trial_id
        or amendment.history.ledger_sequence != checkpoint.history.ledger_sequence
        or amendment.history.ledger_head_sha256 != checkpoint.history.ledger_head_sha256
        or amendment.history.reserved_usage != checkpoint.history.reserved_usage
        or datetime.fromisoformat(amendment.recorded_at).tzinfo is None
    ):
        raise service.AuthoringBoundaryError("native alias amendment identity differs")
    historical = amendment.history if live else _snapshot(model, amendment.history)
    items = validate_epoch_history(root, historical)
    if (
        items[-1].operation_id != amendment.workflow_id
        or f"authoring_policy/results/{items[-1].sequence:04d}.json" in historical.files
    ):
        raise service.AuthoringBoundaryError("native alias original reservation changed")
    for name, ref in historical.files.items():
        if name.startswith(("authoring_policy/decisions/", "authoring_policy/results/")):
            if service.sha256_file(root / name) != ref.sha256:
                raise service.AuthoringBoundaryError("native alias historical ledger changed")
    validation = SupplementSourceValidationV01.model_validate_json(
        service.verify_artifact(root, amendment.source_validation).read_bytes()
    )
    if (validation.source_before, validation.source_after) != (
        amendment.source_before,
        amendment.source_after,
    ):
        raise service.AuthoringBoundaryError("native alias tested source differs")
    for ref in validation.evidence:
        service.verify_artifact(root, ref)

    def resolve(ref):
        """Read original references from the exact archived byte when validating later states."""
        ref = AuthoringArtifactV01.model_validate(ref)
        if not live:
            ref = AuthoringArtifactV01(
                path=f"{snapshot_base(model)}/{ref.sha256}.blob", sha256=ref.sha256
            )
        return service.verify_artifact(root, ref)

    from ..auto_revision.native_alias_recovery import validate_recorded_native_alias_failure

    validate_recorded_native_alias_failure(
        root,
        {k: v.model_dump(mode="json") for k, v in amendment.alias_failure_proof.items()},
        workflow_id=amendment.workflow_id,
        trial_id=amendment.trial_id,
        artifact_resolver=resolve,
    )
    if live:
        from ..auto_revision.native_alias_recovery import validate_native_alias_failure
        from ..config import get_settings
        from .epoch_history import make_epoch_history

        if make_epoch_history(get_settings().repo_root, root) != amendment.history:
            raise service.AuthoringBoundaryError("native alias actual history changed")
        observed = validate_native_alias_failure(root, amendment.workflow_id, amendment.trial_id)
        refs = {
            k: AuthoringArtifactV01.model_validate(v)
            for k, v in observed.items()
            if isinstance(v, dict)
        }
        if refs != amendment.alias_failure_proof:
            raise service.AuthoringBoundaryError("native alias failed-attempt proof changed")
    return amendment.source_after


def native_stage_runtime_source(root, model, checkpoint):
    """Resolve an optional exact source-only amendment without modifying the V04 record."""
    path = root / amendment_path(model)
    if not path.exists():
        return checkpoint.source_after
    return validate_native_alias_amendment(
        root, model, NativeAliasSourceAmendmentV01.model_validate_json(path.read_bytes())
    )


def validated_native_alias_amendment(root, model, workflow_id):
    """Expose the explicit one-shot amended authority to the fourth-attempt guard."""
    amendment = NativeAliasSourceAmendmentV01.model_validate_json(
        (root / amendment_path(model)).read_bytes()
    )
    validate_native_alias_amendment(root, model, amendment)
    if amendment.workflow_id != workflow_id or service.source_digest() != amendment.source_after:
        raise service.AuthoringBoundaryError("native alias workflow/runtime differs")
    return amendment


def append_native_alias_amendment(root, model, amendment):
    """Publish a tested immutable companion without reserving or executing another native call."""
    from ..blender_artifacts import publish_bytes_create_once
    from ..orchestration.locks import _lock_transition_guard

    with _lock_transition_guard(root / "authoring_policy/reservation.lock"):
        path = root / amendment_path(model)
        if path.exists():
            old = NativeAliasSourceAmendmentV01.model_validate_json(path.read_bytes())
            if old != amendment:
                raise service.AuthoringBoundaryError("different native alias amendment exists")
            validate_native_alias_amendment(root, model, amendment)
            return service.artifact(root, path)
        validate_native_alias_amendment(root, model, amendment, live=True)
        if service.source_digest() != amendment.source_after:
            raise service.AuthoringBoundaryError("native alias runtime differs from tested source")
        for ref in [*amendment.history.files.values(), *amendment.alias_failure_proof.values()]:
            publish_bytes_create_once(
                root / f"{snapshot_base(model)}/{ref.sha256}.blob",
                service.verify_artifact(root, ref).read_bytes(),
            )
        validate_native_alias_amendment(root, model, amendment)
        service.publish(path, amendment)
        return service.artifact(root, path)
