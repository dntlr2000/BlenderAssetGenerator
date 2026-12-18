"""Source selection wiring only; synthetic policy decoding is not authority evidence."""

import json
from types import SimpleNamespace as NS

import pytest

from codex_blender_modeler.authoring_policy import quality_paired as pair
from codex_blender_modeler.authoring_policy import service


@pytest.mark.parametrize("policy_source,accepted", [("b" * 64, True), ("a" * 64, False)])
def test_pair_authority_uses_sequence_bound_source(tmp_path, monkeypatch, policy_source, accepted):
    """A repaired sequence accepts its exact source, not the stale proposal source."""
    from codex_blender_modeler.authoring_policy import detail_epoch_runtime as runtime
    from codex_blender_modeler.authoring_policy import detail_epoch_source_repair as repair

    root = tmp_path

    def write(relative, value):
        """Publish synthetic JSON bytes for exact artifact and gate checks."""
        path = root / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(value), encoding="utf-8")
        return service.artifact(root, path)

    proposal = write("proposal.json", {"fixture": "proposal"})
    scene = write("scene.json", {"fixture": "scene"})
    policy_artifact = write("policy.json", {"fixture": "policy"})
    write("workflows/w/authoring_gates/revision.promotion_approval.json", {"fixture": "policy"})
    manifest = write("qa/candidate_reviews/t/decision_manifest.json", {"fixture": "decision"})
    model = NS(mandate=NS(sha256="c" * 64), proposed_source_sha256="a" * 64, baseline_scene=scene)
    decision = NS(
        workflow_id="w",
        trial_id="t",
        baseline_scene_spec=scene,
        candidate_scene_spec=scene,
        comparison_kind="exterior_detail_improved",
        promotable=True,
        model_dump=lambda **kwargs: {"fixture": "decision"},
    )
    policy = NS(
        action="promote",
        epoch_role="structural_detail",
        epoch=proposal,
        job_id=root.name,
        mandate_sha256=model.mandate.sha256,
        source_sha256=policy_source,
        sequence=23,
        operation_id="w.revision.promotion_approval",
        current_source_sha256=scene.sha256,
    )
    monkeypatch.setattr(
        runtime, "AuthoringQualityEpochDecisionV06", NS(model_validate_json=lambda data: policy)
    )
    monkeypatch.setattr(runtime, "epoch_paths", lambda value: ("proposal.json",))
    calls = []

    def resolved_source(received_root, received_model, sequence):
        """Supply a controlled sequence-specific result without simulating repair approval."""
        calls.append((received_root, received_model, sequence))
        return "b" * 64

    monkeypatch.setattr(repair, "decision_source", resolved_source)
    if accepted:
        assert (
            pair._authority(root, model, decision, policy_artifact, require_context=False)
            == manifest
        )
    else:
        with pytest.raises(ValueError, match="authority differs"):
            pair._authority(root, model, decision, policy_artifact, require_context=False)
    assert calls == [(root, model, 23)]
