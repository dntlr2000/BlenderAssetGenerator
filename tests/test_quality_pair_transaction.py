"""Synthetic journaling tests; policy/native quality are never inferred from these fixtures."""

import json
from types import SimpleNamespace as NS

import pytest
from test_paired_revision_contract import _scene_payload

from codex_blender_modeler.authoring_policy import quality_paired as pair
from codex_blender_modeler.authoring_policy import service
from codex_blender_modeler.models import SceneSpec


@pytest.fixture
def transaction(tmp_path, monkeypatch):
    """Isolate the new journal state machine behind explicitly mocked policy and CAS."""
    from codex_blender_modeler import workspace
    from codex_blender_modeler.orchestration import paired_revision

    root = tmp_path / "paired_asset"
    root.mkdir()

    def write(path, value):
        """Write synthetic bytes and return the real digest-bound artifact."""
        path = root / path
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(value), encoding="utf-8")
        return service.artifact(root, path)

    scene = SceneSpec.model_validate(_scene_payload()).model_dump(mode="json")
    before = write("analysis/scene_spec.json", scene)
    baseline = write("analysis/modeling_plan.json", {"original": True})
    scene["revision_notes"].append("Synthetic candidate")
    after = write("candidate_scene.json", scene)
    model_after = write("candidate_model.json", {"candidate": True})
    evidence = write("geometry.json", {"synthetic": True})
    identity = write("candidate_decision.json", {"synthetic": True})
    policy = write("policy.json", {"synthetic": True})
    model = NS(
        epoch_id="fixture",
        baseline_scene=before,
        retained_modeling_plan=baseline,
        paired_modeling_plan=model_after,
        geometry_appearance_decisions=evidence,
    )
    decision = NS(workflow_id="workflow", candidate_scene_spec=after)
    monkeypatch.setattr(pair, "_authority", lambda *args, **kwargs: identity)
    monkeypatch.setattr(pair, "validate_quality_modeling_candidate", lambda *args, **kwargs: None)
    monkeypatch.setattr(workspace, "_require_scene_spec_lock_owner", lambda *args: None)

    def cas(root, owner, relative, expected, content):
        """Use exact comparison in a synthetic backend; no production lock is faked as evidence."""
        assert service.sha256_file(root / relative) == expected
        (root / relative).write_bytes(content)

    monkeypatch.setattr(paired_revision, "_cas", cas)
    return NS(root=root, model=model, decision=decision, policy=policy, cas=cas, write=write)


@pytest.mark.parametrize("crash", [False, True])
def test_exact_commit_and_partial_retry(transaction, monkeypatch, crash):
    """After one owned write, a retry finishes rather than spending or overwriting unknown data."""
    from codex_blender_modeler.orchestration import paired_revision

    t = transaction
    if crash:

        def interrupted(*args):
            """Interrupt after the first exact candidate replacement."""
            t.cas(*args)
            raise RuntimeError("synthetic crash")

        monkeypatch.setattr(paired_revision, "_cas", interrupted)
        with pytest.raises(RuntimeError, match="synthetic crash"):
            pair.apply_quality_pair(t.root, t.model, t.decision, t.policy, "workflow")
        monkeypatch.setattr(paired_revision, "_cas", t.cas)
    result = pair.apply_quality_pair(t.root, t.model, t.decision, t.policy, "workflow")
    again = pair.apply_quality_pair(t.root, t.model, t.decision, t.policy, "workflow")
    assert result == again
    assert (
        service.sha256_file(t.root / "analysis/scene_spec.json")
        == t.decision.candidate_scene_spec.sha256
    )
    receipt = json.loads(service.verify_artifact(t.root, result["pair_receipt"]).read_bytes())
    assert receipt["native_verified"] is False and receipt["human_approval"] is False


def test_unknown_canonical_bytes_are_never_overwritten(transaction):
    """Concurrent user edits after commit remain unchanged even on same-intent retries."""
    t = transaction
    pair.apply_quality_pair(t.root, t.model, t.decision, t.policy, "workflow")
    t.write("analysis/modeling_plan.json", {"user_edit": True})
    with pytest.raises(ValueError, match="unknown canonical"):
        pair.apply_quality_pair(t.root, t.model, t.decision, t.policy, "workflow")
    assert json.loads((t.root / "analysis/modeling_plan.json").read_bytes()) == {"user_edit": True}


def test_exact_rollback_preserves_records_and_prevents_replay(transaction):
    """Rollback restores exact baseline bytes while retaining intent and commit provenance."""
    t = transaction
    pair.apply_quality_pair(t.root, t.model, t.decision, t.policy, "workflow")
    pair.rollback_quality_pair(t.root, t.model, t.decision, t.policy, "workflow")
    pair.rollback_quality_pair(t.root, t.model, t.decision, t.policy, "workflow")
    assert service.sha256_file(t.root / "analysis/scene_spec.json") == t.model.baseline_scene.sha256
    assert (
        service.sha256_file(t.root / "analysis/modeling_plan.json")
        == t.model.retained_modeling_plan.sha256
    )
    directory = pair._directory(t.root, t.model)
    assert all(
        (directory / name).is_file() for name in ("intent.json", "receipt.json", "rollback.json")
    )
    with pytest.raises(ValueError, match="cannot be replayed"):
        pair.apply_quality_pair(t.root, t.model, t.decision, t.policy, "workflow")


def test_changed_archive_blocks_rollback(transaction):
    """A changed archive can never become restored canonical data."""
    t = transaction
    pair.apply_quality_pair(t.root, t.model, t.decision, t.policy, "workflow")
    (pair._directory(t.root, t.model) / "model.before.json").write_text("tamper")
    with pytest.raises(ValueError, match="archive changed"):
        pair.rollback_quality_pair(t.root, t.model, t.decision, t.policy, "workflow")
