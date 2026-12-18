"""Appearance-only append scope and immutable proof tests, not native quality evidence."""

import copy
import json
from types import SimpleNamespace as NS

import pytest
from test_paired_revision_contract import _plan_payload, _scene_payload

from codex_blender_modeler.analysis.models import ModelingPlan
from codex_blender_modeler.authoring_policy import appearance_metadata as metadata
from codex_blender_modeler.authoring_policy import service


@pytest.fixture
def append_scope(tmp_path):
    """Make a real strict plan append with one synthetic allowed atlas target."""
    root = tmp_path / "paired_asset"
    root.mkdir()

    def write(name, value):
        """Write only isolated synthetic fixture files and bind their bytes."""
        path = root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(value if isinstance(value, bytes) else json.dumps(value).encode())
        return service.artifact(root, path)

    old = ModelingPlan.model_validate(_plan_payload()).model_dump(mode="json")
    new = copy.deepcopy(old)
    detail = copy.deepcopy(old["surface_details"][0])
    detail.update(id="atlas_body", uv_strategy="material_atlas")
    new["surface_details"].append(detail)
    before = write("analysis/modeling_plan.json", old)
    candidate = write("epoch_inputs/model.json", new)
    scene = write("analysis/scene_spec.json", _scene_payload())
    scope = NS(
        baseline_modeling_plan=before,
        candidate_modeling_plan=candidate,
        added_detail_ids=["atlas_body"],
        target_ids=["asset.body"],
    )
    model = NS(
        epoch_id="fixture_epoch",
        proposed_source_sha256="a" * 64,
        appearance_metadata_append=scope,
        history=NS(ledger_sequence=1),
        scope=NS(
            uv_targets=["asset.body"],
            surface_detail_targets=["asset.body"],
            material_targets=["mat.body"],
        ),
    )
    return NS(
        root=root,
        write=write,
        old=old,
        new=new,
        model=model,
        scene=scene,
        baseline=(root / before.path).read_bytes(),
    )


def test_append_preserves_every_prior_field(append_scope):
    """A valid append yields exact candidate bytes without canonical writes."""
    f = append_scope
    result = metadata.validate_append_scope(f.root, f.model, f.baseline)
    assert (
        result
        == (f.root / f.model.appearance_metadata_append.candidate_modeling_plan.path).read_bytes()
    )
    assert (f.root / "analysis/modeling_plan.json").read_bytes() == f.baseline


@pytest.mark.parametrize(
    "fault", ["geometry", "history", "identity", "target", "material", "physical"]
)
def test_metadata_cannot_hide_other_changes(append_scope, fault):
    """Reject broad plan rewrites even when a fresh candidate hash is supplied."""
    f = append_scope
    new = copy.deepcopy(f.new)
    if fault == "geometry":
        new["objects"][0]["recommended_geometry"] = "custom_mesh"
    elif fault == "history":
        new["surface_details"][0]["label"] = "changed old evidence"
    elif fault == "identity":
        new["surface_details"][-1]["id"] = "different"
    elif fault == "target":
        new["surface_details"][-1]["parent_object_id"] = "asset.trim"
    elif fault == "material":
        new["surface_details"][-1]["target_material_id"] = "mat.trim"
    else:
        new["surface_details"][-1]["structural"] = True
    f.model.appearance_metadata_append.candidate_modeling_plan = f.write(
        "epoch_inputs/model.json", new
    )
    with pytest.raises((ValueError, PermissionError)):
        metadata.validate_append_scope(f.root, f.model, f.baseline)


@pytest.fixture
def committed(append_scope, monkeypatch):
    """Exercise retained evidence with synthetic policy and independent UV-proof stubs."""
    from codex_blender_modeler.authoring_policy import detail_epoch_promotion

    f = append_scope
    folder = f"authoring_policy/detail_epochs/{f.model.epoch_id}"
    epoch = f.write(folder + "/proposal.json", {"synthetic_epoch": True})
    archive = f.write(folder + "/appearance_metadata/model.before.json", f.baseline)
    uv = f.write("uv/receipt.json", {"synthetic_uv": True})
    policy = NS(
        schema_version="0.5.0",
        action="append_appearance_metadata",
        epoch=epoch,
        epoch_role="appearance_metadata",
        operation_id="metadata-fixture_epoch",
        job_id=f.root.name,
        source_sha256="a" * 64,
        target_sha256=f.model.appearance_metadata_append.candidate_modeling_plan.sha256,
        current_source_sha256=f.scene.sha256,
        sequence=2,
        human_approval=False,
        cost=NS(model_dump=lambda: {"native_calls": 0}),
    )
    policy_artifact = f.write("authoring_policy/decisions/0002.json", {"synthetic_policy": True})
    monkeypatch.setattr(service, "parse_decision", lambda raw: policy)
    monkeypatch.setattr(
        detail_epoch_promotion, "validate_epoch_uv_promotion", lambda *args: {"receipt": uv}
    )
    intent = metadata.AppearanceMetadataIntentV02(
        job_id=f.root.name,
        epoch_id=f.model.epoch_id,
        operation_id=policy.operation_id,
        source_sha256="a" * 64,
        epoch_proposal=epoch,
        policy_decision=policy_artifact,
        baseline_archive=archive,
        candidate=f.model.appearance_metadata_append.candidate_modeling_plan,
        scene=f.scene,
        uv_evidence={"receipt": uv},
    )
    ipath = folder + "/appearance_metadata/intent.json"
    intent_artifact = f.write(ipath, intent.model_dump(mode="json"))
    f.write("analysis/modeling_plan.json", (f.root / intent.candidate.path).read_bytes())
    receipt = metadata.AppearanceMetadataReceiptV02(
        intent=intent_artifact,
        canonical_modeling_plan_sha256=intent.candidate.sha256,
        scene_sha256=f.scene.sha256,
    )
    rpath = folder + "/appearance_metadata/receipt.json"
    receipt_artifact = f.write(rpath, receipt.model_dump(mode="json"))
    f.write(
        "authoring_policy/results/0002.json",
        dict(
            outcome="succeeded",
            decision_sha256=policy_artifact.sha256,
            result_sha256=receipt_artifact.sha256,
        ),
    )
    f.receipt_path = rpath
    return f


def test_committed_metadata_proof(committed):
    """Exact archive, UV predecessor, policy, scene and result prove one committed append."""
    assert metadata.validate_committed_metadata(committed.root, committed.model)


def test_missing_result_is_pending_only_in_explicit_recovery(committed):
    """A receipt without a completed policy result cannot fund ordinary later work."""
    (committed.root / "authoring_policy/results/0002.json").unlink()
    with pytest.raises(PermissionError):
        metadata.validate_committed_metadata(committed.root, committed.model)
    assert (
        metadata.validate_committed_metadata(committed.root, committed.model, allow_pending=True)
        is False
    )


def test_changed_current_scene_is_not_metadata_recovery(committed):
    """Metadata authority cannot silently cover a concurrent geometry change."""
    committed.write("analysis/scene_spec.json", {"unexpected": True})
    with pytest.raises((ValueError, PermissionError)):
        metadata.validate_committed_metadata(committed.root, committed.model, allow_pending=True)


def test_atomic_append_recovers_receipt_interruption_without_second_reservation(
    append_scope, monkeypatch
):
    """The host CAS can finalize its own exact interrupted write; authority is stubbed here."""
    from contextlib import nullcontext

    from codex_blender_modeler.authoring_policy import detail_epoch_promotion
    from codex_blender_modeler.authoring_policy import detail_epoch_runtime as runtime

    f = append_scope
    folder = f"authoring_policy/detail_epochs/{f.model.epoch_id}"
    epoch = f.write(folder + "/proposal.json", {"synthetic_epoch": True})
    uv = f.write("uv/receipt.json", {"synthetic_uv": True})
    reservations = []
    policy_holder = []
    monkeypatch.setattr(metadata, "job_dir", lambda job: f.root)
    monkeypatch.setattr(metadata, "canonical_scene_spec_write_lock", lambda *args: nullcontext())
    monkeypatch.setattr(metadata, "_require_scene_spec_lock_owner", lambda *args: None)
    monkeypatch.setattr(runtime, "detail_epoch_context", lambda *args, **kwargs: nullcontext())
    monkeypatch.setattr(
        metadata, "parse_detail_epoch", lambda raw: f.model
    )
    monkeypatch.setattr(
        detail_epoch_promotion, "validate_epoch_uv_promotion", lambda *args: {"receipt": uv}
    )

    def reserve(root, operation, target, scene):
        """Record a single synthetic exact reservation for the host transaction test."""
        reservations.append(operation)
        policy = NS(
            schema_version="0.5.0",
            action="append_appearance_metadata",
            epoch=epoch,
            epoch_role="appearance_metadata",
            operation_id=operation,
            job_id=f.root.name,
            source_sha256="a" * 64,
            target_sha256=target,
            current_source_sha256=scene,
            sequence=2,
            human_approval=False,
            cost=NS(model_dump=lambda: {"native_calls": 0}),
        )
        f.write("authoring_policy/decisions/0002.json", {"synthetic_policy": True})
        policy_holder.append(policy)
        return policy

    def close(root, policy, *, outcome, result_sha256):
        """Publish only the synthetic action's actual result digest."""
        f.write(
            "authoring_policy/results/0002.json",
            dict(
                outcome=outcome,
                decision_sha256=service.sha256_file(root / "authoring_policy/decisions/0002.json"),
                result_sha256=result_sha256,
            ),
        )

    real_publish = service.publish
    failed_once = []

    def interrupted_publish(path, model):
        """Simulate one crash after canonical CAS and before immutable receipt publication."""
        if path.name == "receipt.json" and not failed_once:
            failed_once.append(True)
            raise RuntimeError("synthetic interruption")
        return real_publish(path, model)

    monkeypatch.setattr(runtime, "reserve_metadata", reserve)
    monkeypatch.setattr(service, "parse_decision", lambda raw: policy_holder[0])
    monkeypatch.setattr(service, "close", close)
    monkeypatch.setattr(service, "publish", interrupted_publish)
    with pytest.raises(RuntimeError, match="synthetic interruption"):
        metadata.append_appearance_metadata(f.root.name, epoch.path)
    assert (
        service.sha256_file(f.root / "analysis/modeling_plan.json")
        == f.model.appearance_metadata_append.candidate_modeling_plan.sha256
    )
    result = metadata.append_appearance_metadata(f.root.name, epoch.path)
    assert result == metadata.append_appearance_metadata(f.root.name, epoch.path)
    assert reservations == ["metadata-fixture_epoch"]
    assert metadata.validate_committed_metadata(f.root, f.model)
