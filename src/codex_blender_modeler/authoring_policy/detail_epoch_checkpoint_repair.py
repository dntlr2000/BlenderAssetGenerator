"""Append-only source repair at a fully completed UV checkpoint; no budget changes."""

from typing import Literal

from pydantic import Field

from . import service
from .epoch_history import EpochHistoryV01, validate_epoch_history
from .models import AuthoringArtifactV01, AuthoringOperationResultV01, Digest, StrictModel
from .supplement import SupplementSourceValidationV01


class DetailEpochSourceRepairV02(StrictModel):
    """Preserve paid old-source decisions and bind only future decisions to tested new source."""

    schema_version: Literal["0.2.0"] = "0.2.0"
    kind: Literal["detail_epoch_completed_uv_source_repair"] = (
        "detail_epoch_completed_uv_source_repair"
    )
    proposal: AuthoringArtifactV01
    activation: AuthoringArtifactV01
    source_before: Digest
    source_after: Digest
    source_validation: AuthoringArtifactV01
    history: EpochHistoryV01
    canonical_scene: AuthoringArtifactV01
    checkpoint_proof: dict[str, AuthoringArtifactV01] = Field(min_length=8)
    added_native_allowance: Literal[0] = 0
    added_role_allowance: Literal[0] = 0
    authority_kind: Literal["request_authorized_host_policy"] = "request_authorized_host_policy"
    human_approval: Literal[False] = False
    reason: str = Field(min_length=1)
    recorded_at: str


def checkpoint_path(model):
    """Use a distinct immutable companion, never reinterpret zero-consumption V01."""
    return f"authoring_policy/detail_epochs/{model.epoch_id}/completed_uv_source_repair.json"


def _snapshot(root, model, history):
    """Read exact preserved checkpoint bytes after future canonical metadata changes."""
    base = f"authoring_policy/detail_epochs/{model.epoch_id}/source_checkpoint/history"
    data = history.model_dump(mode="json")
    data["files"] = {
        name: service.artifact(root, root / f"{base}/{item.sha256}.blob").model_dump(mode="json")
        for name, item in history.files.items()
    }
    rebound = EpochHistoryV01.model_validate(data)
    if any(rebound.files[name].sha256 != item.sha256 for name, item in history.files.items()):
        raise service.AuthoringBoundaryError("UV checkpoint snapshot differs")
    return rebound


def validate_checkpoint_repair(root, model, repair, *, live=False):
    """Rehash activated identity, paid prefix, immutable proof and new source tests."""
    from datetime import datetime

    from .detail_epoch import parse_detail_epoch
    from .detail_epoch_runtime import _activation, epoch_paths
    from .detail_epoch_source_repair import initial_effective_source

    if (
        parse_detail_epoch((root / epoch_paths(model)[0]).read_bytes()) != model
        or repair.proposal != service.artifact(root, root / epoch_paths(model)[0])
        or repair.activation != service.artifact(root, root / epoch_paths(model)[1])
        or repair.source_before != initial_effective_source(root, model)
        or repair.source_before == repair.source_after
        or repair.history.ledger_sequence <= model.history.ledger_sequence
        or repair.history.job_id != root.name
        or repair.canonical_scene.path != "analysis/scene_spec.json"
        or repair.canonical_scene.sha256 == model.baseline_scene.sha256
        or datetime.fromisoformat(repair.recorded_at).tzinfo is None
    ):
        raise service.AuthoringBoundaryError("completed UV source repair identity differs")
    _activation(root, model)
    history = repair.history if live else _snapshot(root, model, repair.history)
    items = validate_epoch_history(root, history)
    for name, item in repair.history.files.items():
        if name.startswith(("authoring_policy/decisions/", "authoring_policy/results/")):
            if service.sha256_file(service.contained(root, name)) != item.sha256:
                raise service.AuthoringBoundaryError("checkpoint paid prefix changed")
    for item in [repair.canonical_scene, *repair.checkpoint_proof.values()]:
        if not live and item.path in repair.history.files:
            from .epoch_history import verify_declared_history_artifact

            verify_declared_history_artifact(
                root,
                item,
                repair.history,
                f"authoring_policy/detail_epochs/{model.epoch_id}/source_checkpoint/history",
            )
        else:
            service.verify_artifact(root, item)
    proof = SupplementSourceValidationV01.model_validate_json(
        service.verify_artifact(root, repair.source_validation).read_bytes()
    )
    if (proof.source_before, proof.source_after) != (repair.source_before, repair.source_after):
        raise service.AuthoringBoundaryError("checkpoint source validation differs")
    for item in proof.evidence:
        if not live and item.path in repair.history.files:
            from .epoch_history import verify_declared_history_artifact

            verify_declared_history_artifact(
                root,
                item,
                repair.history,
                f"authoring_policy/detail_epochs/{model.epoch_id}/source_checkpoint/history",
            )
        else:
            service.verify_artifact(root, item)
    if live:
        from ..config import get_settings
        from .epoch_history import make_epoch_history

        if make_epoch_history(get_settings().repo_root, root) != repair.history:
            raise service.AuthoringBoundaryError("checkpoint live history changed")
    suffix = items[model.history.ledger_sequence :]
    if (
        len(suffix) != 2
        or [item.action for item in suffix] != ["author_uv", "promote"]
        or any(
            item.source_sha256 != repair.source_before or item.epoch != repair.proposal
            for item in suffix
        )
    ):
        raise service.AuthoringBoundaryError(
            "checkpoint must contain only completed UV reservation and promotion"
        )
    expected_keys = {
        "decision",
        "receipt",
        "inventory",
        "scene_artifact",
        "policy_decision",
        "promotion_attempt",
        "workflow_state",
    }
    for item in suffix:
        for kind, folder in (("policy_decision", "decisions"), ("policy_result", "results")):
            key = f"{kind}_{item.sequence:04d}"
            expected_keys.add(key)
            if repair.checkpoint_proof.get(key) != service.artifact(
                root, root / f"authoring_policy/{folder}/{item.sequence:04d}.json"
            ):
                raise service.AuthoringBoundaryError("checkpoint proof targets another paid record")
    if (
        set(repair.checkpoint_proof) != expected_keys
        or repair.checkpoint_proof["scene_artifact"].sha256 != repair.canonical_scene.sha256
    ):
        raise service.AuthoringBoundaryError("checkpoint proof keys or canonical scene differ")
    for item in suffix:
        result = AuthoringOperationResultV01.model_validate_json(
            (root / f"authoring_policy/results/{item.sequence:04d}.json").read_bytes()
        )
        if result.outcome != "succeeded":
            raise service.AuthoringBoundaryError("checkpoint UV operation is not successful")
    return repair.source_after


def append_checkpoint_source_repair(root, model, repair):
    """Validate actual completed native evidence in read-only scope, then append once under lock."""
    from ..blender_artifacts import publish_bytes_create_once
    from ..orchestration.locks import _lock_transition_guard
    from . import detail_epoch_runtime as runtime
    from .detail_epoch_promotion import validate_uv_checkpoint

    if runtime.active_context(root) is not None:
        raise service.AuthoringBoundaryError(
            "checkpoint repair must start outside active authoring"
        )
    with _lock_transition_guard(root / "authoring_policy/reservation.lock"):
        path = root / checkpoint_path(model)
        if path.exists():
            existing = DetailEpochSourceRepairV02.model_validate_json(path.read_bytes())
            if existing != repair:
                raise service.AuthoringBoundaryError(
                    "completed UV already has another source repair"
                )
            validate_checkpoint_repair(root, model, repair)
            return service.artifact(root, path)
        validate_checkpoint_repair(root, model, repair, live=True)
        if service.source_digest() != repair.source_after:
            raise service.AuthoringBoundaryError(
                "checkpoint repair runtime differs from tested source"
            )
        context = runtime.EpochContext(
            root.resolve(), repair.proposal, model, validation_source=repair.source_after
        )
        token = runtime._ACTIVE.set(context)
        try:
            observed = validate_uv_checkpoint(
                root,
                model,
                repair.canonical_scene.sha256,
                expected_source=repair.source_before,
                ledger_sequence=repair.history.ledger_sequence,
                ledger_head_sha256=repair.history.ledger_head_sha256,
            )
            # Native candidate artifacts and policy artifacts have different model classes.
            # Compare the complete strict serialized contract, never Python class identity.
            normalized = {
                key: AuthoringArtifactV01.model_validate(value.model_dump(mode="json"))
                for key, value in observed.items()
            }
            if normalized != repair.checkpoint_proof:
                raise service.AuthoringBoundaryError("completed UV native checkpoint differs")
        finally:
            runtime._ACTIVE.reset(token)
        base = f"authoring_policy/detail_epochs/{model.epoch_id}/source_checkpoint/history"
        for item in repair.history.files.values():
            dest = service.contained(root, f"{base}/{item.sha256}.blob")
            data = service.verify_artifact(root, item).read_bytes()
            dest.parent.mkdir(parents=True, exist_ok=True)
            if dest.exists():
                if dest.read_bytes() != data:
                    raise service.AuthoringBoundaryError(
                        "interrupted UV checkpoint snapshot differs"
                    )
            else:
                publish_bytes_create_once(dest, data)
        validate_checkpoint_repair(root, model, repair)
        if service.source_digest() != repair.source_after:
            raise service.AuthoringBoundaryError("checkpoint source changed before publication")
        service.publish(path, repair)
        return service.artifact(root, path)
