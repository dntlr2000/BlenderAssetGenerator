"""Synthetic scene-transition proof tests; these are not native asset evidence."""

from types import SimpleNamespace as NS

import pytest
from test_authoring_postpromotion_guard import promoted  # noqa: F401

from codex_blender_modeler.authoring_policy import supplement_promotion
from codex_blender_modeler.authoring_policy.models import AuthoringArtifactV01
from codex_blender_modeler.authoring_policy.supplement_runtime import AuthoringSupplementDecisionV04
from codex_blender_modeler.auto_revision import candidate_review_service


@pytest.fixture
def proof(promoted, monkeypatch):  # noqa: F811
    """Extend the hashed synthetic promotion fixture with an exact V04 policy."""
    f = promoted
    singleton = f.write("authoring_policy/supplement.json", {"synthetic": True})
    model = NS(
        baseline_scene=f.intent.baseline_scene,
        history=NS(ledger_sequence=1),
        proposed_source_sha256="a" * 64,
        mandate=NS(sha256="b" * 64),
    )
    policy_model = AuthoringSupplementDecisionV04(
        job_id="asset",
        mandate_sha256="b" * 64,
        source_sha256="a" * 64,
        sequence=2,
        previous_sha256="c" * 64,
        operation_id="wf-repair.revision.promotion_approval",
        action="promote",
        target_sha256="d" * 64,
        current_source_sha256="e" * 64,
        reason="Synthetic test only",
        cost={},
        created_at="fixture",
        supplement=AuthoringArtifactV01(**singleton),
        supplement_role="revision",
    )
    policy = f.write("authoring_policy/decisions/0002.json", policy_model.model_dump(mode="json"))
    plan = f.write(
        "workflows/wf-repair/plan.json",
        dict(
            workflow_id="wf-repair",
            job_id="asset",
            steps=[
                dict(
                    tool_name="promote_candidate_revision",
                    step_id="revision.promote",
                    parameters=dict(trial_id="cr-repair"),
                )
            ],
        ),
    )
    actual = f.receipt["final_canonical_sha256"]
    candidate = f.write("qa/candidate_reviews/cr-repair/candidate_scene.json", b"candidate fixture")
    f.receipt.update(policy_decision=policy, approval_identity_sha256=policy["sha256"])
    receipt = f.write(f.receipt_path, f.receipt)
    f.write(
        "authoring_policy/results/0002.json",
        dict(outcome="succeeded", decision_sha256=policy["sha256"]),
    )
    f.attempt.update(plan_sha256=plan["sha256"], outputs=[receipt])
    f.write(f.attempt_path, f.attempt)
    monkeypatch.setattr(
        candidate_review_service,
        "validate_candidate_review_decision",
        lambda *a, **k: NS(
            candidate_scene_spec=AuthoringArtifactV01(**candidate),
            workflow_id="wf-repair",
            comparison_kind="structural",
        ),
    )
    return NS(f=f, model=model, actual=actual)


def test_scene_proof_accepts_exact_success_without_replaying(proof):
    """Only the matching completed geometry transition can explain a changed scene."""
    supplement_promotion.validate_promoted_scene(
        proof.f.root, proof.model, proof.actual, "wf-repair"
    )


@pytest.mark.parametrize("fault", ["archive", "attempt", "result", "canonical", "foreign_workflow"])
def test_scene_proof_rejects_tamper(proof, fault):
    """Refuse missing, altered and cross-workflow evidence."""
    f = proof.f
    owner = "wf-repair"
    if fault == "archive":
        f.write(f.receipt["archived_scene_spec"]["path"], b"tamper")
    elif fault == "attempt":
        f.write(f.attempt_path, {**f.attempt, "status": "running"})
    elif fault == "result":
        f.write("authoring_policy/results/0002.json", {"outcome": "failed"})
    elif fault == "canonical":
        f.write("analysis/scene_spec.json", b"tamper")
    else:
        owner = "wf-foreign"
    with pytest.raises((ValueError, RuntimeError, PermissionError)):
        supplement_promotion.validate_promoted_scene(f.root, proof.model, proof.actual, owner)


def test_later_material_build_does_not_rewrite_scene_history(proof):
    """Canonical blend replacement does not erase immutable geometry promotion authority."""
    proof.f.write("blender/scene.blend", b"different subsequent material build")
    supplement_promotion.validate_promoted_scene(proof.f.root, proof.model, proof.actual)
