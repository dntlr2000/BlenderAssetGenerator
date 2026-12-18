"""Synthetic checkpoint transition tests; real native proofs are tested separately."""

from types import SimpleNamespace

import pytest
from test_authoring_continuation import scope  # noqa:F401
from test_authoring_continuation_boundary import continuation_job  # noqa:F401
from test_authoring_source_transition import plan, repaired  # noqa:F401
from test_detail_epoch import epoch_runtime, predecessor  # noqa:F401
from test_standard_supplement import proposal, runtime  # noqa:F401

from codex_blender_modeler.authoring_policy import service
from codex_blender_modeler.authoring_policy.detail_epoch_checkpoint_repair import (
    DetailEpochSourceRepairV02,
    append_checkpoint_source_repair,
)
from codex_blender_modeler.authoring_policy.detail_epoch_source_repair import (
    decision_source,
    effective_source,
)
from codex_blender_modeler.authoring_policy.epoch_history import make_epoch_history
from codex_blender_modeler.authoring_policy.models import AuthoringCostV01
from codex_blender_modeler.authoring_policy.supplement import SupplementSourceValidationV01


@pytest.fixture
def checkpoint(epoch_runtime, monkeypatch):  # noqa:F811
    """Create two actually hashed V05 records; native proof itself is explicitly synthetic."""
    e = epoch_runtime
    r = e.root
    payload = {
        "intent": "revise_asset",
        "steps": [
            {
                "step_id": "evaluate",
                "execution_mode": "host",
                "tool_name": "evaluate_candidate_revision",
            },
            {
                "step_id": "revision.promotion_approval",
                "execution_mode": "agent",
                "approval_gate": True,
            },
            {
                "step_id": "promote",
                "execution_mode": "host",
                "tool_name": "promote_candidate_revision",
            },
        ],
    }
    service.publish(r / "workflows/uv-complete/plan.json", payload)
    with e.api.detail_epoch_context(r, e.artifact, workflow_id="uv-complete", role="uv_only"):
        e.api.activate(r)
        base = service.reserve(
            r,
            operation_id="uv-complete",
            action="author_uv",
            target_sha256=service.sha256_file(r / "workflows/uv-complete/plan.json"),
            current_source_sha256=e.model.baseline_scene.sha256,
            reason="synthetic UV",
            cost=AuthoringCostV01(
                build=4,
                inventory=4,
                qa_sets=2,
                qa_evaluations=2,
                diagnostic_images=8,
                promotion=1,
                native_calls=16,
            ),
        )
        gate = service.reserve(
            r,
            operation_id="uv-complete.revision.promotion_approval",
            action="promote",
            target_sha256="d" * 64,
            current_source_sha256=e.model.baseline_scene.sha256,
            reason="synthetic gate",
            cost=AuthoringCostV01(),
        )
        service.close(r, gate, outcome="succeeded", result_sha256="e" * 64)
        service.close(r, base, outcome="succeeded", result_sha256="f" * 64)
    # Valid JSON whitespace differentiates the mocked promoted scene; no geometry claim.
    scene = r / "analysis/scene_spec.json"
    scene.write_bytes(scene.read_bytes() + b"\n")
    history = make_epoch_history(e.repo, r)
    proofs = {}
    for key in (
        "decision",
        "receipt",
        "inventory",
        "policy_decision",
        "promotion_attempt",
        "workflow_state",
    ):
        path = r / f"checkpoint_inputs/{key}.json"
        service.publish(path, {"synthetic": key})
        proofs[key] = service.artifact(r, path)
    proofs["scene_artifact"] = service.artifact(r, scene)
    for item in (base, gate):
        for kind, folder in (("policy_decision", "decisions"), ("policy_result", "results")):
            proofs[f"{kind}_{item.sequence:04d}"] = service.artifact(
                r, r / f"authoring_policy/{folder}/{item.sequence:04d}.json"
            )
    validation = SupplementSourceValidationV01(
        source_before=e.model.proposed_source_sha256,
        source_after="a" * 64,
        passed=True,
        evidence=list(proofs.values()),
    )
    service.publish(r / "checkpoint_inputs/source.json", validation)
    repair = DetailEpochSourceRepairV02(
        proposal=service.artifact(r, r / e.api.epoch_paths(e.model)[0]),
        activation=service.artifact(r, r / e.api.epoch_paths(e.model)[1]),
        source_before=e.model.proposed_source_sha256,
        source_after="a" * 64,
        source_validation=service.artifact(r, r / "checkpoint_inputs/source.json"),
        history=history,
        canonical_scene=service.artifact(r, scene),
        checkpoint_proof=proofs,
        reason="source-context reentry repair",
        recorded_at=service.now(),
    )
    from codex_blender_modeler import config
    from codex_blender_modeler.authoring_policy import detail_epoch_promotion

    monkeypatch.setattr(config, "get_settings", lambda: SimpleNamespace(repo_root=e.repo))
    monkeypatch.setattr(service, "source_digest", lambda: "a" * 64)
    from codex_blender_modeler.auto_revision.candidate_review_models import CandidateReviewArtifact

    native_proofs = dict(proofs)
    for key in ("inventory", "scene_artifact"):
        native_proofs[key] = CandidateReviewArtifact.model_validate(proofs[key].model_dump())
    monkeypatch.setattr(
        detail_epoch_promotion, "validate_uv_checkpoint", lambda *args, **kw: native_proofs
    )
    monkeypatch.setattr(e.api, "_scene", lambda *args, **kwargs: None)
    return SimpleNamespace(e=e, repair=repair, base=base, gate=gate)


def test_paid_checkpoint_preserves_old_source_and_does_not_add_budget(checkpoint):
    """Paid records stay old; material uses new source and original remaining reserve."""
    c = checkpoint
    e = c.e
    r = e.root
    before = {p: p.read_bytes() for p in (r / "authoring_policy").rglob("*.json")}
    artifact = append_checkpoint_source_repair(r, e.model, c.repair)
    assert append_checkpoint_source_repair(r, e.model, c.repair) == artifact
    snapshot = r / f"authoring_policy/detail_epochs/{e.model.epoch_id}/source_checkpoint/history"
    blobs = list(snapshot.iterdir())
    assert all(path.is_file() and path.suffix == ".blob" for path in blobs)
    assert {path.stem for path in blobs} == {
        item.sha256 for item in c.repair.history.files.values()
    }
    assert max(len(str(path)) for path in blobs) < 260
    assert effective_source(r, e.model) == "a" * 64
    assert decision_source(r, e.model, c.base.sequence) == c.repair.source_before
    target = plan(
        r,
        "after-repair",
        intent="material_authoring",
        tools=(
            "build_scene",
            "inspect_scene",
            "inspect_materials",
            "render_material_swatches",
            "run_visual_qa",
            "promote_material_contracts",
        ),
    )
    with e.api.detail_epoch_context(r, e.artifact, workflow_id="after-repair", role="material"):
        decision = service.reserve(
            r,
            operation_id="after-repair",
            action="revise_local_material",
            target_sha256=target,
            current_source_sha256=c.repair.canonical_scene.sha256,
            reason="synthetic remaining material",
            cost=AuthoringCostV01(
                build=1, inventory=2, qa_sets=1, qa_evaluations=1, promotion=1, native_calls=5
            ),
        )
        assert decision.source_sha256 == "a" * 64
        used = service.usage(service.decisions(r, service.load_mandate(r)))
        assert used["native_calls"] == 72
    assert all(p.read_bytes() == raw for p, raw in before.items())
    cumulative = make_epoch_history(e.repo, r)
    assert cumulative.reserved_usage["native_calls"] == 72


@pytest.mark.parametrize("field,value", [("source_before", "c" * 64), ("source_after", "c" * 64)])
def test_paid_checkpoint_wrong_sources_fail(checkpoint, field, value):
    """Unverified source transitions cannot acquire remaining finite authority."""
    c = checkpoint
    with pytest.raises(service.AuthoringBoundaryError):
        append_checkpoint_source_repair(
            c.e.root, c.e.model, c.repair.model_copy(update={field: value})
        )


def test_provisional_reads_cannot_reserve_close_or_escape_on_failure(checkpoint, monkeypatch):
    """Proof reads can load the mandate, but cannot mutate; rejected context never leaks."""
    c = checkpoint
    e = c.e
    monkeypatch.setattr(service, "source_digest", lambda: e.model.proposed_source_sha256)

    def failing_proof(root, model, **kwargs):
        """Exercise real read and mutation entrypoints during provisional proof evaluation."""
        assert service.load_mandate(root)
        assert e.api.active_context(root).validated is False
        with pytest.raises(service.AuthoringBoundaryError, match="read-only validation"):
            service.reserve(
                root,
                operation_id="forbidden",
                action="qa",
                target_sha256="a" * 64,
                current_source_sha256="b" * 64,
                reason="must not run",
                cost=AuthoringCostV01(),
            )
        with pytest.raises(service.AuthoringBoundaryError, match="read-only validation"):
            service.close(root, c.base, outcome="succeeded", result_sha256="d" * 64)
        with pytest.raises(service.AuthoringBoundaryError, match="cannot nest"):
            with e.api.detail_epoch_context(root, e.artifact):
                pytest.fail("unvalidated nested context escaped")
        raise ValueError("synthetic invalid native evidence")

    monkeypatch.setattr(e.api, "_scene", failing_proof)
    with pytest.raises(ValueError, match="synthetic invalid"):
        with e.api.detail_epoch_context(e.root, e.artifact):
            pytest.fail("invalid context yielded")
    assert e.api.active_context(e.root) is None


def test_checkpoint_native_artifact_hash_mismatch_still_rejected(checkpoint, monkeypatch):
    """Cross-model normalization must not ignore one changed native artifact digest."""
    from codex_blender_modeler.authoring_policy import detail_epoch_promotion
    from codex_blender_modeler.auto_revision.candidate_review_models import CandidateReviewArtifact

    c = checkpoint
    wrong = dict(c.repair.checkpoint_proof)
    value = wrong["inventory"].model_dump()
    value["sha256"] = "f" * 64
    wrong["inventory"] = CandidateReviewArtifact.model_validate(value)
    monkeypatch.setattr(detail_epoch_promotion, "validate_uv_checkpoint", lambda *a, **kw: wrong)
    with pytest.raises(service.AuthoringBoundaryError, match="native checkpoint differs"):
        append_checkpoint_source_repair(c.e.root, c.e.model, c.repair)


def test_checkpoint_historical_canonical_uses_exact_archive(checkpoint):
    """A later geometry epoch does not invalidate the paid old UV checkpoint source identity."""
    from codex_blender_modeler.authoring_policy.detail_epoch_checkpoint_repair import (
        validate_checkpoint_repair,
    )

    c = checkpoint
    append_checkpoint_source_repair(c.e.root, c.e.model, c.repair)
    scene = c.e.root / "analysis/scene_spec.json"
    scene.write_bytes(b'{"new_epoch_geometry":true}')
    assert validate_checkpoint_repair(c.e.root, c.e.model, c.repair) == c.repair.source_after
    with pytest.raises((ValueError, service.AuthoringBoundaryError)):
        validate_checkpoint_repair(c.e.root, c.e.model, c.repair, live=True)
    archive = c.e.root / (
        f"authoring_policy/detail_epochs/{c.e.model.epoch_id}/source_checkpoint/history/"
        f"{c.repair.canonical_scene.sha256}.blob"
    )
    archive.write_bytes(b"changed")
    with pytest.raises((ValueError, service.AuthoringBoundaryError)):
        validate_checkpoint_repair(c.e.root, c.e.model, c.repair)
