"""Historical rejected evidence reads are not fresh current-canonical admission."""

import json
from types import SimpleNamespace as NS

import pytest

from codex_blender_modeler.authoring_policy import detail_epoch_runtime as runtime
from codex_blender_modeler.authoring_policy import revision_intent as intents
from codex_blender_modeler.authoring_policy import service
from codex_blender_modeler.authoring_policy.models import AuthoringRevisionIntentV01
from codex_blender_modeler.authoring_policy.quality_rejected_candidate import (
    QualityRejectedCandidateBasisV01,
)


def test_paid_historical_read_uses_frozen_baseline_not_new_admission(tmp_path, monkeypatch):
    """Synthetic paid-context boundary: later material does not reread current geometry as old."""
    root = tmp_path

    def put(name, value):
        """Publish only synthetic isolated fixture bytes."""
        path = root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(value))
        return service.artifact(root, path)

    owner = "old-workflow"
    oldintent = AuthoringRevisionIntentV01(
        job_id=root.name,
        purpose="structural",
        basis_review=put("old_review.json", {}),
        baseline_scene=put("oldbaseline.json", {}),
        target_ids=["armor"],
        defect="old",
        previous_strategy="mesh",
        proposed_strategy="mesh",
        hypothesis="Old synthetic correction.",
    )
    prior = put("prior_intent.json", oldintent.model_dump(mode="json"))
    put(f"workflows/{owner}/request.json", {"authoring_revision_intent": prior.model_dump()})
    state = put(f"workflows/{owner}/state.json", {"workflow_id": owner})
    dec = put("authoring_policy/decisions/0001.json", {"fixture": "exact inherited bytes"})
    review = put("review.json", {"comparison": "regressed"})
    result = put(
        "authoring_policy/results/0001.json",
        {
            "outcome": "candidate_rejected",
            "decision_sha256": dec.sha256,
            "result_sha256": review.sha256,
        },
    )
    baseline = put("analysis/scene_spec.json", {"before": 1})
    modeling = put("analysis/modeling_plan.json", {"before": 1})
    ref = put("proof.json", {})
    basis = QualityRejectedCandidateBasisV01(
        parent_proposal=ref,
        workflow_state=state,
        base_decision=dec,
        base_result=result,
        evaluation_attempt=ref,
        candidate_decision=ref,
        visual_review=review,
        inherited_native_failure=ref,
        canonical_scene=baseline,
        canonical_modeling_plan=modeling,
        corrected_revision=ref,
        corrected_candidate=ref,
    )
    bref = put("basis.json", basis.model_dump(mode="json"))
    model = NS(
        schema_version="0.5.0",
        basis_review=bref,
        baseline_scene=baseline,
        scope=NS(structural_targets=["armor"]),
        limits=NS(structural_detail=1),
        history=NS(files={dec.path: dec, result.path: result}),
    )
    request = NS(workflow_id="paid", authoring_detail_epoch=ref)
    put("workflows/paid/authoring_binding.json", {})
    monkeypatch.setattr(runtime, "active_context", lambda root: NS(role="material"))
    # This boundary test separately stubs the already-tested exact V06 paid-history verifier.
    monkeypatch.setattr(intents, "_historical_uv_epoch", lambda *a, **k: model)
    archived = []
    monkeypatch.setattr(
        intents,
        "_verify_historical_failure_baseline",
        lambda root, model, ref: archived.append(ref),
    )
    import codex_blender_modeler.authoring_policy.quality_rejected_candidate as rejected

    def forbidden(*args, **kwargs):
        """Historical reads must never invoke fresh admission against changed canonical."""
        raise AssertionError("Fresh admission forbidden")

    monkeypatch.setattr(rejected, "validate_rejected_parent", forbidden)
    put("analysis/scene_spec.json", {"after": 2})
    put("analysis/modeling_plan.json", {"after": 2})
    intent = oldintent.model_copy(
        update={
            "basis_review": bref,
            "baseline_scene": baseline,
            "defect": "rejected_candidate_silhouette_regression",
        }
    )
    intents._validate_rejected_intent(root, request, intent, require_current=False)
    assert archived == [baseline, modeling]
    with pytest.raises(service.AuthoringBoundaryError, match="exact structural"):
        intents._validate_rejected_intent(root, request, intent, require_current=True)
    resultpath = root / result.path
    resultpath.write_text(resultpath.read_text().replace("candidate_rejected", "succeeded"))
    with pytest.raises(service.AuthoringBoundaryError, match="stale authoring evidence"):
        intents._validate_rejected_intent(root, request, intent, require_current=False)
