"""Synthetic policy/native boundaries around the real paired commit/rollback promotion glue."""

import json

import pytest
from test_quality_pair_transaction import transaction  # noqa: F401

from codex_blender_modeler.authoring_policy import detail_epoch_runtime, service, workflow
from codex_blender_modeler.auto_revision import candidate_review_service as candidate
from codex_blender_modeler.workspace import sha256_file


@pytest.mark.parametrize("fail_native", [False, True])
def test_quality_promote_commits_or_restores_both(transaction, monkeypatch, fail_native):  # noqa: F811
    """Exercise real journal glue; synthetic policy and native output are not asset validation."""
    t = transaction
    root = t.root
    t.model.schema_version = "0.5.0"
    t.decision.comparison_kind = "exterior_detail_improved"
    t.decision.baseline_scene_spec = t.model.baseline_scene
    t.decision.trial_id = "trial"
    t.decision.job_id = root.name
    t.decision.workflow_id = "workflow"
    trial = root / "qa/candidate_reviews/trial"
    trial.mkdir(parents=True)
    (trial / "decision_manifest.json").write_text('{"synthetic":true}')
    policy = type("Policy", (), dict(sequence=1))()
    t.write("authoring_policy/decisions/0001.json", {"synthetic": True})
    monkeypatch.setattr(candidate, "job_dir", lambda _: root)
    monkeypatch.setattr(workflow, "binding", lambda *a: {"synthetic": True})
    monkeypatch.setattr(workflow, "promotion_authority", lambda *a: policy)
    monkeypatch.setattr(candidate, "validate_candidate_review_decision", lambda *a, **k: t.decision)
    monkeypatch.setattr(
        detail_epoch_runtime, "active_context", lambda _: type("Context", (), dict(model=t.model))()
    )
    monkeypatch.setattr(service, "close", lambda *a, **k: None)
    monkeypatch.setattr(
        candidate, "collect_build_provenance", lambda *a, **k: {"fingerprint": "a" * 64}
    )
    calls = []

    def rebuild(root, job, **kwargs):
        """Emulate native failure once, then require current-mode rollback rebuild."""
        calls.append(kwargs)
        if fail_native and len(calls) == 1:
            raise RuntimeError("synthetic native failure")
        assert kwargs == ({"material_plan_mode": "scene_spec_only"} if len(calls) == 1 else {})
        paths = []
        for name, data in [
            ("blender/scene.blend", b"synthetic"),
            ("reports/scene_inventory.json", b"{}"),
            ("reports/validation.json", b'{"ok":true}'),
        ]:
            path = root / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(data)
            paths.append(path)
        return tuple(paths)

    monkeypatch.setattr(candidate, "_rebuild_canonical", rebuild)
    if fail_native:
        with pytest.raises(RuntimeError, match="synthetic native failure"):
            candidate.promote_candidate_review(root.name, "trial", workflow_id="workflow")
    else:
        result = candidate.promote_candidate_review(root.name, "trial", workflow_id="workflow")
        assert result.status == "promoted"
    receipt = json.loads((trial / "promotion_receipt.json").read_bytes())
    assert receipt["status"] == ("rolled_back" if fail_native else "promoted")
    assert sha256_file(root / "analysis/scene_spec.json") == (
        t.model.baseline_scene.sha256 if fail_native else t.decision.candidate_scene_spec.sha256
    )
    assert sha256_file(root / "analysis/modeling_plan.json") == (
        t.model.retained_modeling_plan.sha256
        if fail_native
        else t.model.paired_modeling_plan.sha256
    )
