"""One exact appearance-plan append after proven UV promotion, never a legacy approval."""

from __future__ import annotations

import hashlib
import json
import os
from typing import Literal
from uuid import uuid4

from ..analysis.models import ModelingPlan
from ..blender_artifacts import publish_bytes_create_once
from ..orchestration.paired_revision import validate_modeling_change
from ..workspace import _require_scene_spec_lock_owner, canonical_scene_spec_write_lock, job_dir
from . import service
from .detail_epoch import parse_detail_epoch
from .detail_epoch_source_repair import effective_source
from .models import AuthoringArtifactV01, Digest, StrictModel


class AppearanceMetadataIntentV02(StrictModel):
    """Bind a native-free append transaction to its exact request-authorized reservation."""

    schema_version: Literal["0.2.0"] = "0.2.0"
    job_id: str
    epoch_id: str
    operation_id: str
    source_sha256: Digest
    epoch_proposal: AuthoringArtifactV01
    policy_decision: AuthoringArtifactV01
    baseline_archive: AuthoringArtifactV01
    candidate: AuthoringArtifactV01
    scene: AuthoringArtifactV01
    uv_evidence: dict[str, AuthoringArtifactV01]
    human_approval: Literal[False] = False


class AppearanceMetadataReceiptV02(StrictModel):
    """Record an actual atomic metadata append without claiming asset acceptance."""

    schema_version: Literal["0.2.0"] = "0.2.0"
    status: Literal["committed"] = "committed"
    intent: AuthoringArtifactV01
    canonical_modeling_plan_sha256: Digest
    scene_sha256: Digest
    human_approval: Literal[False] = False


def _paths(root, model):
    """Keep every transaction file under one exact epoch-owned directory."""
    return service.contained(
        root, f"authoring_policy/detail_epochs/{model.epoch_id}/appearance_metadata"
    )


def _uv_evidence(root, model):
    """Normalize exact artifacts from the independently validated UV predecessor."""
    from .detail_epoch_promotion import validate_epoch_uv_promotion

    return {
        name: AuthoringArtifactV01(path=value.path, sha256=value.sha256)
        for name, value in validate_epoch_uv_promotion(root, model).items()
    }


def validate_append_scope(root, model, before_bytes):
    """Permit only the named additive atlas declarations, preserving every prior field."""
    scope = model.appearance_metadata_append
    if scope is None or scope.baseline_modeling_plan.path != "analysis/modeling_plan.json":
        raise service.AuthoringBoundaryError("epoch has no exact appearance metadata scope")
    if hashlib.sha256(before_bytes).hexdigest() != scope.baseline_modeling_plan.sha256:
        raise service.AuthoringBoundaryError("appearance metadata baseline differs")
    old = ModelingPlan.model_validate_json(before_bytes)
    candidate = service.verify_artifact(root, scope.candidate_modeling_plan)
    new = ModelingPlan.model_validate_json(candidate.read_bytes())
    validate_modeling_change(old, new)
    before, after = old.model_dump(mode="json"), new.model_dump(mode="json")
    if any(before[key] != after[key] for key in before if key != "surface_details"):
        raise service.AuthoringBoundaryError("appearance append changed unrelated plan fields")
    prefix = len(before["surface_details"])
    if after["surface_details"][:prefix] != before["surface_details"]:
        raise service.AuthoringBoundaryError("appearance append rewrote historical details")
    additions = after["surface_details"][prefix:]
    if [d["id"] for d in additions] != scope.added_detail_ids:
        raise service.AuthoringBoundaryError("appearance added detail identity differs")
    scene = json.loads((root / "analysis/scene_spec.json").read_bytes())
    objects = {obj["id"]: obj for obj in scene["objects"]}
    if set(d["parent_object_id"] for d in additions) != set(scope.target_ids):
        raise service.AuthoringBoundaryError("appearance target inventory differs")
    for detail in additions:
        parent = detail["parent_object_id"]
        if (
            parent not in model.scope.uv_targets
            or parent not in model.scope.surface_detail_targets
            or parent not in objects
            or detail["representation"] != "texture_channels"
            or detail["uv_strategy"] != "material_atlas"
            or detail["target_material_id"] != objects[parent]["material_id"]
            or detail["target_material_id"] not in model.scope.material_targets
            or detail["silhouette_affecting"]
            or detail["structural"]
            or detail["gameplay_relevant"]
            or detail["physical_transparency_required"]
        ):
            raise service.AuthoringBoundaryError("appearance declaration widens exact UV scope")
    return candidate.read_bytes()


def _read_intent(root, model):
    """Rehash retained transaction inputs without recursing into the reservation ledger."""
    from .detail_epoch_runtime import epoch_paths

    folder = _paths(root, model)
    intent = AppearanceMetadataIntentV02.model_validate_json((folder / "intent.json").read_bytes())
    expected_epoch = service.artifact(root, service.contained(root, epoch_paths(model)[0]))
    if (
        intent.job_id != root.name
        or intent.epoch_id != model.epoch_id
        or intent.operation_id != f"metadata-{model.epoch_id}"
        or intent.source_sha256 != effective_source(root, model)
        or intent.epoch_proposal != expected_epoch
        or intent.candidate != model.appearance_metadata_append.candidate_modeling_plan
    ):
        raise service.AuthoringBoundaryError("appearance metadata intent identity differs")
    for artifact in [
        intent.epoch_proposal,
        intent.policy_decision,
        intent.baseline_archive,
        intent.candidate,
        *intent.uv_evidence.values(),
    ]:
        service.verify_artifact(root, artifact)
    if intent.scene.path != "analysis/scene_spec.json":
        raise service.AuthoringBoundaryError("appearance scene identity differs")
    service.verify_artifact(root, intent.scene)
    if intent.uv_evidence != _uv_evidence(root, model):
        raise service.AuthoringBoundaryError("appearance UV predecessor proof differs")
    validate_append_scope(
        root, model, service.verify_artifact(root, intent.baseline_archive).read_bytes()
    )
    policy = service.parse_decision(
        service.verify_artifact(root, intent.policy_decision).read_bytes()
    )
    if (
        policy.schema_version != "0.5.0"
        or policy.action != "append_appearance_metadata"
        or policy.epoch != expected_epoch
        or policy.epoch_role != "appearance_metadata"
        or policy.operation_id != intent.operation_id
        or policy.job_id != root.name
        or policy.source_sha256 != effective_source(root, model)
        or policy.target_sha256 != intent.candidate.sha256
        or policy.current_source_sha256 != intent.scene.sha256
        or policy.sequence <= model.history.ledger_sequence
        or policy.human_approval
        or any(policy.cost.model_dump().values())
    ):
        raise service.AuthoringBoundaryError("appearance metadata authority differs")
    return intent, policy


def validate_committed_metadata(root, model, require_current=True, allow_pending=False):
    """Verify a committed append, or exact interrupted append for metadata-only recovery."""
    folder = _paths(root, model)
    intent, policy = _read_intent(root, model)
    current = service.sha256_file(root / "analysis/modeling_plan.json")
    if require_current and current != intent.candidate.sha256:
        raise service.AuthoringBoundaryError("appearance canonical plan differs")
    receipt_path = folder / "receipt.json"
    result_path = root / f"authoring_policy/results/{policy.sequence:04d}.json"
    if not receipt_path.exists() or not result_path.exists():
        if allow_pending and current in {intent.baseline_archive.sha256, intent.candidate.sha256}:
            return False
        raise service.AuthoringBoundaryError("appearance transaction lacks completed evidence")
    receipt = AppearanceMetadataReceiptV02.model_validate_json(receipt_path.read_bytes())
    result = json.loads(result_path.read_bytes())
    if (
        receipt.intent != service.artifact(root, folder / "intent.json")
        or receipt.canonical_modeling_plan_sha256 != intent.candidate.sha256
        or receipt.scene_sha256 != intent.scene.sha256
        or result.get("outcome") != "succeeded"
        or result.get("decision_sha256") != intent.policy_decision.sha256
        or result.get("result_sha256") != service.sha256_file(receipt_path)
    ):
        raise service.AuthoringBoundaryError("appearance committed receipt/result differs")
    return True


def append_appearance_metadata(job_id: str, epoch_path: str):
    """Execute one exact controller-owned native-free append with CAS and crash finalization."""
    from . import detail_epoch_runtime as runtime

    root = job_dir(job_id)
    artifact = service.artifact(root, service.contained(root, epoch_path))
    model = parse_detail_epoch(
        service.verify_artifact(root, artifact).read_bytes()
    )
    owner = f"metadata-{model.epoch_id}"
    with runtime.detail_epoch_context(
        root, artifact, workflow_id=owner, role="appearance_metadata"
    ):
        with canonical_scene_spec_write_lock(job_id, owner):
            folder = _paths(root, model)
            folder.mkdir(parents=True, exist_ok=True)
            if (folder / "intent.json").exists():
                intent, policy = _read_intent(root, model)
            else:
                evidence = _uv_evidence(root, model)
                baseline = (root / "analysis/modeling_plan.json").read_bytes()
                after = validate_append_scope(root, model, baseline)
                scene = service.artifact(root, root / "analysis/scene_spec.json")
                policy = runtime.reserve_metadata(
                    root, owner, hashlib.sha256(after).hexdigest(), scene.sha256
                )
                archive = folder / "model.before.json"
                if archive.exists():
                    if archive.read_bytes() != baseline:
                        raise service.AuthoringBoundaryError("interrupted metadata archive differs")
                else:
                    publish_bytes_create_once(archive, baseline)
                intent = AppearanceMetadataIntentV02(
                    job_id=job_id,
                    epoch_id=model.epoch_id,
                    operation_id=owner,
                    source_sha256=effective_source(root, model),
                    epoch_proposal=service.artifact(
                        root, service.contained(root, runtime.epoch_paths(model)[0])
                    ),
                    policy_decision=service.artifact(
                        root, root / f"authoring_policy/decisions/{policy.sequence:04d}.json"
                    ),
                    baseline_archive=service.artifact(root, archive),
                    candidate=model.appearance_metadata_append.candidate_modeling_plan,
                    scene=scene,
                    uv_evidence=evidence,
                )
                service.publish(folder / "intent.json", intent)
            target = root / "analysis/modeling_plan.json"
            current = service.sha256_file(target)
            if current == intent.baseline_archive.sha256:
                content = service.verify_artifact(root, intent.candidate).read_bytes()
                temporary = target.with_name(f".modeling-plan-metadata-{uuid4().hex}.tmp")
                publish_bytes_create_once(temporary, content)
                _require_scene_spec_lock_owner(root, job_id, owner)
                service.verify_artifact(root, intent.scene)
                if service.sha256_file(target) != intent.baseline_archive.sha256:
                    raise service.AuthoringBoundaryError("appearance CAS source changed")
                os.replace(temporary, target)
            elif current != intent.candidate.sha256:
                raise service.AuthoringBoundaryError(
                    "appearance CAS refuses unknown canonical state"
                )
            receipt_path = folder / "receipt.json"
            if not receipt_path.exists():
                receipt = AppearanceMetadataReceiptV02(
                    intent=service.artifact(root, folder / "intent.json"),
                    canonical_modeling_plan_sha256=intent.candidate.sha256,
                    scene_sha256=intent.scene.sha256,
                )
                service.publish(receipt_path, receipt)
            result = root / f"authoring_policy/results/{policy.sequence:04d}.json"
            if not result.exists():
                service.close(
                    root,
                    policy,
                    outcome="succeeded",
                    result_sha256=service.sha256_file(receipt_path),
                )
            validate_committed_metadata(root, model)
            return service.artifact(root, receipt_path).model_dump()
