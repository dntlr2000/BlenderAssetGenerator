"""Exact quality-epoch scene/model transactions; never manual-guarded authority."""

import json

from ..analysis.models import ModelingPlan
from ..blender_artifacts import publish_bytes_create_once
from ..models import SceneSpec
from . import service

TARGETS = {"scene": "analysis/scene_spec.json", "model": "analysis/modeling_plan.json"}


def _directory(root, model):
    """Select one contained epoch-specific transaction journal."""
    return service.contained(root, f"authoring_policy/detail_epochs/{model.epoch_id}/quality_pair")


def _baseline(root, model, kind):
    """Read exact original bytes from canonical state or a verified immutable archive."""
    item = model.baseline_scene if kind == "scene" else model.retained_modeling_plan
    original = service.contained(root, item.path)
    if original.is_file() and service.sha256_file(original) == item.sha256:
        return original
    archive = _directory(root, model) / f"{kind}.before.json"
    if not archive.is_file() or service.sha256_file(archive) != item.sha256:
        raise ValueError("quality pair baseline differs and has no exact archive")
    return archive


def validate_quality_modeling_candidate(root, model, *, candidate_spec=None):
    """Permit only declared obsolete omissions to be superseded, preserving other evidence."""
    from ..orchestration.paired_revision import validate_modeling_change, validate_pair

    if model.schema_version != "0.5.0" or model.paired_modeling_plan is None:
        raise ValueError("quality paired modeling requires an explicit V05 companion")
    old = ModelingPlan.model_validate_json(_baseline(root, model, "model").read_bytes())
    new = ModelingPlan.model_validate_json(
        service.verify_artifact(root, model.paired_modeling_plan).read_bytes()
    )
    evidence = json.loads(
        service.verify_artifact(root, model.geometry_appearance_decisions).read_bytes()
    )
    removed = model.superseded_surface_detail_ids
    old_details = {item.id: item for item in old.surface_details}
    if (
        len(removed) != len(set(removed))
        or any(
            key not in old_details or old_details[key].representation != "omit" for key in removed
        )
        or set(removed) & {item.id for item in new.surface_details}
        or evidence.get("source_modeling_sha256") != model.retained_modeling_plan.sha256
        or evidence.get("candidate_modeling_sha256") != model.paired_modeling_plan.sha256
        or evidence.get("removed_stale_decision_ids") != removed
        or evidence.get("geometry_object_ids") != [obj.id for obj in new.objects]
        or evidence.get("atlas_detail_ids") != [item.id for item in new.surface_details]
    ):
        raise ValueError("quality geometry/appearance supersession evidence differs")
    records = evidence.get("decisions", [])
    ids = [item.get("id") for item in records]
    targets = {obj.id for obj in new.objects}
    if (
        not records
        or len(ids) != len(set(ids))
        or any(not key for key in ids)
        or any(
            item.get("object_id") not in targets
            or item.get("representation") not in {"geometry", "texture_channels"}
            for item in records
        )
        or not set(model.scope.structural_targets)
        <= {item["object_id"] for item in records if item["representation"] == "geometry"}
    ):
        raise ValueError("quality appearance decisions exceed or omit exact semantic targets")
    projected = old.model_copy(
        update={"surface_details": [item for item in old.surface_details if item.id not in removed]}
    )
    validate_modeling_change(projected, new)
    baseline = SceneSpec.model_validate_json(_baseline(root, model, "scene").read_bytes())
    selected = candidate_spec if candidate_spec is not None else baseline
    validate_pair(root, baseline, selected, projected, new)
    return new


def validate_quality_modeling_pair(root, model):
    """Expose the pure admission validator without publishing policy or changing files."""
    return validate_quality_modeling_candidate(root, model)


def _authority(root, model, decision, policy_artifact, *, require_context):
    """Validate stored V06 ownership and exact candidate bytes without loading the ledger."""
    from .detail_epoch_runtime import AuthoringQualityEpochDecisionV06, active_context, epoch_paths
    from .detail_epoch_source_repair import decision_source

    policy = AuthoringQualityEpochDecisionV06.model_validate_json(
        service.verify_artifact(root, policy_artifact).read_bytes()
    )
    proposal = service.artifact(root, root / epoch_paths(model)[0])
    if (
        policy.action != "promote"
        or policy.epoch_role != "structural_detail"
        or policy.epoch != proposal
        or policy.job_id != root.name
        or policy.mandate_sha256 != model.mandate.sha256
        or policy.source_sha256 != decision_source(root, model, policy.sequence)
        or policy.operation_id != f"{decision.workflow_id}.revision.promotion_approval"
        or policy.current_source_sha256 != model.baseline_scene.sha256
        or decision.baseline_scene_spec.sha256 != model.baseline_scene.sha256
        or decision.comparison_kind != "exterior_detail_improved"
        or not decision.promotable
    ):
        raise ValueError("quality paired promotion authority differs")
    manifest = service.contained(
        root, f"qa/candidate_reviews/{decision.trial_id}/decision_manifest.json"
    )
    if json.loads(manifest.read_bytes()) != decision.model_dump(mode="json"):
        raise ValueError("quality candidate decision changed")
    gate = service.contained(
        root, f"workflows/{decision.workflow_id}/authoring_gates/revision.promotion_approval.json"
    )
    if gate.read_bytes() != service.verify_artifact(root, policy_artifact).read_bytes():
        raise ValueError("quality promotion gate differs from stored exact policy")
    if require_context:
        current = active_context(root)
        if (
            current is None
            or not current.validated
            or current.model != model
            or current.workflow_id != decision.workflow_id
            or current.role != "structural_detail"
            or service.source_digest() != policy.source_sha256
        ):
            raise ValueError("quality paired write requires its validated structural context")
    service.verify_artifact(root, decision.candidate_scene_spec)
    return service.artifact(root, manifest)


def _intent(root, model, decision, policy_artifact, decision_artifact):
    """Describe the exact two-file transition and no broader quality acceptance."""
    return dict(
        schema_version="0.1.0",
        kind="quality_epoch_pair",
        job_id=root.name,
        workflow_id=decision.workflow_id,
        epoch_id=model.epoch_id,
        policy=policy_artifact.model_dump(mode="json"),
        decision=decision_artifact.model_dump(mode="json"),
        geometry_appearance_decisions=model.geometry_appearance_decisions.model_dump(mode="json"),
        before={"scene": model.baseline_scene.sha256, "model": model.retained_modeling_plan.sha256},
        after={
            "scene": decision.candidate_scene_spec.sha256,
            "model": model.paired_modeling_plan.sha256,
        },
        archives={
            f"{kind}.{phase}": {
                "path": str(
                    (_directory(root, model) / f"{kind}.{phase}.json").relative_to(root)
                ).replace("\\", "/"),
                "sha256": (
                    (
                        model.baseline_scene.sha256
                        if kind == "scene"
                        else model.retained_modeling_plan.sha256
                    )
                    if phase == "before"
                    else (
                        decision.candidate_scene_spec.sha256
                        if kind == "scene"
                        else model.paired_modeling_plan.sha256
                    )
                ),
            }
            for kind in TARGETS
            for phase in ("before", "after")
        },
        native_verified=False,
        material_ready=False,
        human_approval=False,
    )


def _load_journal(root, model):
    """Rehash every journaled before/after byte before recovery or read-only use."""
    directory = _directory(root, model)
    value = json.loads((directory / "intent.json").read_bytes())
    for kind in TARGETS:
        for phase in ("before", "after"):
            if service.sha256_file(directory / f"{kind}.{phase}.json") != value[phase][kind]:
                raise ValueError("quality pair archive changed")
    return directory, value


def apply_quality_pair(root, model, decision, policy_artifact, lock_owner_id):
    """Journal and CAS exactly two files; resume only known own before/after bytes."""
    from ..orchestration.paired_revision import _cas
    from ..workspace import _require_scene_spec_lock_owner

    _require_scene_spec_lock_owner(root, root.name, lock_owner_id)
    identity = _authority(root, model, decision, policy_artifact, require_context=True)
    candidate = SceneSpec.model_validate_json(
        service.verify_artifact(root, decision.candidate_scene_spec).read_bytes()
    )
    validate_quality_modeling_candidate(root, model, candidate_spec=candidate)
    expected = _intent(root, model, decision, policy_artifact, identity)
    directory = _directory(root, model)
    directory.mkdir(parents=True, exist_ok=True)
    if (directory / "rollback.json").exists():
        raise ValueError("rolled-back quality pair cannot be replayed")
    if not (directory / "intent.json").exists():
        after = {
            "scene": service.verify_artifact(root, decision.candidate_scene_spec),
            "model": service.verify_artifact(root, model.paired_modeling_plan),
        }
        for kind, relative in TARGETS.items():
            before = service.contained(root, relative)
            if service.sha256_file(before) != expected["before"][kind]:
                raise ValueError("quality pair canonical baseline changed")
            publish_bytes_create_once(directory / f"{kind}.before.json", before.read_bytes())
            publish_bytes_create_once(directory / f"{kind}.after.json", after[kind].read_bytes())
        service.publish(directory / "intent.json", expected)
    _, actual = _load_journal(root, model)
    if actual != expected:
        raise ValueError("quality pair cannot inherit another transaction intent")
    for kind, relative in TARGETS.items():
        _authority(root, model, decision, policy_artifact, require_context=True)
        service.verify_artifact(root, model.paired_modeling_plan)
        service.verify_artifact(root, model.geometry_appearance_decisions)
        for other, path in TARGETS.items():
            if service.sha256_file(service.contained(root, path)) not in {
                expected["before"][other],
                expected["after"][other],
            }:
                raise ValueError("quality pair refuses unknown canonical bytes")
        current = service.sha256_file(service.contained(root, relative))
        if current != expected["after"][kind]:
            _cas(
                root,
                lock_owner_id,
                relative,
                current,
                (directory / f"{kind}.after.json").read_bytes(),
            )
    if any(
        service.sha256_file(root / path) != expected["after"][kind]
        for kind, path in TARGETS.items()
    ):
        raise ValueError("quality pair changed before commit")
    receipt = dict(
        schema_version="0.1.0",
        kind="quality_pair_file_commit",
        status="committed",
        intent_sha256=service.sha256_file(directory / "intent.json"),
        after=expected["after"],
        native_verified=False,
        material_ready=False,
        human_approval=False,
    )
    service.publish(directory / "receipt.json", receipt)
    return {
        "archived_scene_spec": str((directory / "scene.before.json").resolve()),
        "pair_receipt": service.artifact(root, directory / "receipt.json"),
    }


def validate_committed_quality_pair(root, model):
    """Prove the file commit without active-context, ledger loading or native acceptance claims."""
    from ..auto_revision.candidate_review_models import parse_authoring_candidate_decision
    from .models import AuthoringArtifactV01

    directory, intent = _load_journal(root, model)
    if (directory / "rollback.json").exists():
        raise ValueError("quality pair is rolled back")
    identity = AuthoringArtifactV01.model_validate(intent["decision"])
    decision = parse_authoring_candidate_decision(
        service.verify_artifact(root, identity).read_bytes()
    )
    policy = AuthoringArtifactV01.model_validate(intent["policy"])
    checked = _authority(root, model, decision, policy, require_context=False)
    if intent != _intent(root, model, decision, policy, checked):
        raise ValueError("committed quality pair identity changed")
    validate_quality_modeling_candidate(root, model)
    receipt = json.loads((directory / "receipt.json").read_bytes())
    expected = dict(
        schema_version="0.1.0",
        kind="quality_pair_file_commit",
        status="committed",
        intent_sha256=service.sha256_file(directory / "intent.json"),
        after=intent["after"],
        native_verified=False,
        material_ready=False,
        human_approval=False,
    )
    if receipt != expected or any(
        service.sha256_file(root / path) != intent["after"][kind] for kind, path in TARGETS.items()
    ):
        raise ValueError("quality pair committed canonical hashes differ")
    return service.artifact(root, directory / "receipt.json")


def rollback_quality_pair(root, model, decision, policy_artifact, lock_owner_id):
    """Restore both exact candidate files after native failure; never overwrite unknown edits."""
    from ..orchestration.paired_revision import _cas
    from ..workspace import _require_scene_spec_lock_owner

    _require_scene_spec_lock_owner(root, root.name, lock_owner_id)
    identity = _authority(root, model, decision, policy_artifact, require_context=True)
    directory, intent = _load_journal(root, model)
    if intent != _intent(root, model, decision, policy_artifact, identity):
        raise ValueError("quality rollback differs from exact transaction")
    started = directory / "rollback_started.json"
    if not started.exists():
        if any(
            service.sha256_file(root / path) != intent["after"][kind]
            for kind, path in TARGETS.items()
        ):
            raise ValueError("quality rollback requires the exact committed candidate pair")
        service.publish(started, {"intent_sha256": service.sha256_file(directory / "intent.json")})
    elif json.loads(started.read_bytes()) != {
        "intent_sha256": service.sha256_file(directory / "intent.json")
    }:
        raise ValueError("quality rollback journal changed")
    for kind, relative in TARGETS.items():
        current = service.sha256_file(root / relative)
        if current not in {intent["before"][kind], intent["after"][kind]}:
            raise ValueError("quality rollback refuses concurrent edits")
        if current != intent["before"][kind]:
            _cas(
                root,
                lock_owner_id,
                relative,
                current,
                (directory / f"{kind}.before.json").read_bytes(),
            )
    service.publish(
        directory / "rollback.json",
        dict(
            intent_sha256=service.sha256_file(directory / "intent.json"),
            restored=intent["before"],
            native_verified=False,
            material_ready=False,
            human_approval=False,
        ),
    )
    return {"archived_scene_spec": str(directory / "scene.before.json")}
