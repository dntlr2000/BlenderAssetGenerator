"""Opt-in read-only actual promotion proof regression, never native or authority activation."""

import os
from pathlib import Path

import pytest

from codex_blender_modeler.authoring_policy import (
    appearance_metadata,
    service,
)
from codex_blender_modeler.authoring_policy import (
    detail_epoch_runtime as runtime,
)
from codex_blender_modeler.authoring_policy.detail_epoch import parse_detail_epoch
from codex_blender_modeler.authoring_policy.detail_epoch_promotion import (
    validate_epoch_uv_promotion,
)
from codex_blender_modeler.authoring_policy.detail_epoch_source_repair import effective_source


def test_actual_promoted_fresh_context_readonly(monkeypatch):
    """Read real proofs under synthetic source matching, without granting execution authority."""
    selected = os.environ.get("CBM_TEST_READONLY_EPOCH_ROOT")
    epoch_path = os.environ.get("CBM_TEST_READONLY_EPOCH_PROPOSAL")
    if not selected or not epoch_path:
        pytest.skip("requires explicit read-only job/proposal evidence opt-in")
    root = Path(selected).resolve()
    monkeypatch.setenv("CBM_WORKSPACE_ROOT", str(root.parent))
    artifact = service.artifact(root, root / epoch_path)
    model = parse_detail_epoch((root / epoch_path).read_bytes())
    expected = effective_source(root, model)
    # Snapshot code differs from recorded source: this is an explicit synthetic test condition.
    # Neither activation nor real runtime authorization is claimed by matching this one digest.
    monkeypatch.setattr(service, "source_digest", lambda: expected)

    def forbid(*args, **kwargs):
        """Fail if evidence inspection attempts to publish, reserve, activate or launch Blender."""
        pytest.fail("read-only actual proof test attempted mutation")

    for name in ("publish", "reserve", "close"):
        monkeypatch.setattr(service, name, forbid)
    monkeypatch.setattr(runtime, "activate", forbid)
    before = {
        p: service.sha256_file(p)
        for folder in ("authoring_policy", "analysis")
        for p in (root / folder).rglob("*")
        if p.is_file()
    }
    assert runtime.active_context(root) is None
    with runtime.detail_epoch_context(
        root, artifact, workflow_id="metadata-" + model.epoch_id, role="appearance_metadata"
    ):
        assert runtime.active_context(root).validated
        proof = validate_epoch_uv_promotion(root, model)
        assert proof["scene_artifact"].sha256 == service.sha256_file(
            root / "analysis/scene_spec.json"
        )
        patch = model.appearance_metadata_append
        current = (root / "analysis/modeling_plan.json").read_bytes()
        if (
            service.sha256_file(root / "analysis/modeling_plan.json")
            == patch.baseline_modeling_plan.sha256
        ):
            appearance_metadata.validate_append_scope(root, model, current)
        else:
            appearance_metadata.validate_committed_metadata(root, model)
    assert runtime.active_context(root) is None
    with runtime.detail_epoch_context(
        root, artifact, workflow_id="readonly-material-proof", role="material"
    ):
        validate_epoch_uv_promotion(root, model)
        from codex_blender_modeler.authoring_policy.workflow import continuation

        assert isinstance(continuation(root), dict)
        assert runtime.active_context(root).validated
    assert runtime.active_context(root) is None
    assert all(service.sha256_file(path) == sha for path, sha in before.items())
    assert set(before) == {
        p
        for folder in ("authoring_policy", "analysis")
        for p in (root / folder).rglob("*")
        if p.is_file()
    }


def test_actual_checkpoint_pending_new_source_is_readonly(monkeypatch):
    """A synthetic new-source validation scope reads real native proof but cannot mutate or nest."""
    from codex_blender_modeler.authoring_policy.detail_epoch_promotion import validate_uv_checkpoint
    from codex_blender_modeler.authoring_policy.epoch_history import make_epoch_history
    from codex_blender_modeler.authoring_policy.models import AuthoringCostV01

    selected = os.environ.get("CBM_TEST_READONLY_EPOCH_ROOT")
    proposal = os.environ.get("CBM_TEST_READONLY_EPOCH_PROPOSAL")
    if not selected or not proposal:
        pytest.skip("requires explicit read-only job/proposal evidence opt-in")
    root = Path(selected).resolve()
    monkeypatch.setenv("CBM_WORKSPACE_ROOT", str(root.parent))
    artifact = service.artifact(root, root / proposal)
    model = parse_detail_epoch((root / proposal).read_bytes())
    old = effective_source(root, model)
    synthetic_new = "f" * 64 if old != "f" * 64 else "e" * 64
    history = make_epoch_history(root.parent.parent, root)
    before = {
        p: service.sha256_file(p)
        for folder in ("authoring_policy", "analysis")
        for p in (root / folder).rglob("*")
        if p.is_file()
    }
    monkeypatch.setattr(service, "source_digest", lambda: synthetic_new)

    def no_publish(*args, **kwargs):
        """Trap unexpected writes independently of the policy guard being tested."""
        pytest.fail("read-only checkpoint attempted artifact publication")

    monkeypatch.setattr(service, "publish", no_publish)
    current = runtime.EpochContext(
        root, artifact, model, validated=False, validation_source=synthetic_new
    )
    token = runtime._ACTIVE.set(current)
    try:
        proof = validate_uv_checkpoint(
            root,
            model,
            service.sha256_file(root / "analysis/scene_spec.json"),
            expected_source=old,
            ledger_sequence=history.ledger_sequence,
            ledger_head_sha256=history.ledger_head_sha256,
        )
        assert len(proof) == 11
        with pytest.raises(service.AuthoringBoundaryError, match="read-only validation"):
            service.reserve(
                root,
                operation_id="FORBIDDEN",
                action="qa",
                target_sha256="a" * 64,
                current_source_sha256="b" * 64,
                reason="must be blocked",
                cost=AuthoringCostV01(),
            )
        decision = service.parse_decision(
            (root / f"authoring_policy/decisions/{history.ledger_sequence:04d}.json").read_bytes()
        )
        with pytest.raises(service.AuthoringBoundaryError, match="read-only validation"):
            service.close(root, decision, outcome="failed", result_sha256="c" * 64)
        with pytest.raises(service.AuthoringBoundaryError, match="cannot nest"):
            with runtime.detail_epoch_context(root, artifact):
                pytest.fail("nested authority was entered")
        assert not current.validated
    finally:
        runtime._ACTIVE.reset(token)
    assert runtime.active_context(root) is None
    assert all(service.sha256_file(path) == sha for path, sha in before.items())
    assert set(before) == {
        p
        for folder in ("authoring_policy", "analysis")
        for p in (root / folder).rglob("*")
        if p.is_file()
    }
