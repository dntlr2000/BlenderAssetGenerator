"""Synthetic scene-transition proof tests; these are not native asset evidence."""

from types import SimpleNamespace as NS

import pytest
from test_authoring_postpromotion_guard import promoted  # noqa: F401

from codex_blender_modeler.authoring_policy import detail_epoch_promotion
from codex_blender_modeler.authoring_policy.detail_epoch_runtime import (
    AuthoringDetailEpochDecisionV05,
)
from codex_blender_modeler.authoring_policy.models import AuthoringArtifactV01
from codex_blender_modeler.auto_revision import candidate_review_service


@pytest.fixture
def proof(promoted, monkeypatch):  # noqa: F811
    """Extend the hashed synthetic promotion fixture with an exact V04 policy."""
    f = promoted
    singleton = f.write("authoring_policy/detail_epochs/fixture/proposal.json", {"synthetic": True})
    model = NS(
        schema_version="0.2.0",
        baseline_scene=f.intent.baseline_scene,
        epoch_id="fixture",
        history=NS(ledger_sequence=1),
        proposed_source_sha256="a" * 64,
        mandate=NS(sha256="b" * 64),
    )
    policy_model = AuthoringDetailEpochDecisionV05(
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
        epoch=AuthoringArtifactV01(**singleton),
        epoch_role="uv_only",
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
        dict(outcome="succeeded", decision_sha256=policy["sha256"], result_sha256=actual),
    )
    f.attempt.update(plan_sha256=plan["sha256"], outputs=[receipt])
    f.write(f.attempt_path, f.attempt)
    monkeypatch.setattr(
        candidate_review_service,
        "validate_candidate_review_decision",
        lambda *a, **k: NS(
            candidate_scene_spec=AuthoringArtifactV01(**candidate),
            workflow_id="wf-repair",
            comparison_kind="uv_only",
            promotable=True,
            candidate_inventory=AuthoringArtifactV01(
                **f.write("qa/candidate_reviews/cr-repair/uv_inventory.json", {})
            ),
        ),
    )
    return NS(f=f, model=model, actual=actual)


def test_scene_proof_accepts_exact_success_without_replaying(proof):
    """Only the matching completed geometry transition can explain a changed scene."""
    detail_epoch_promotion.validate_promoted_scene(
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
        detail_epoch_promotion.validate_promoted_scene(f.root, proof.model, proof.actual, owner)


def test_later_material_build_does_not_rewrite_scene_history(proof):
    """Canonical blend replacement does not erase immutable geometry promotion authority."""
    proof.f.write("blender/scene.blend", b"different subsequent material build")
    detail_epoch_promotion.validate_promoted_scene(proof.f.root, proof.model, proof.actual)


def test_metadata_predecessor_returns_immutable_artifacts(proof):
    """A metadata append receives exact UV provenance, never an implicit appearance approval."""
    result = detail_epoch_promotion.validate_epoch_uv_promotion(proof.f.root, proof.model)
    assert set(result) == {"decision", "receipt", "inventory", "scene_artifact", "policy_decision"}
    assert result["scene_artifact"].sha256 == proof.actual


def test_promotion_uses_validated_effective_source(proof, monkeypatch):
    """A validated repair source is used without changing the immutable proposal."""
    from codex_blender_modeler.authoring_policy import detail_epoch_source_repair

    old_source = proof.model.proposed_source_sha256
    proof.model.proposed_source_sha256 = "f" * 64
    seen = []

    def validated_source(root, model, sequence):
        """Isolate source resolver dispatch; repair validation has its own tests."""
        seen.append((root, model.proposed_source_sha256))
        return old_source

    monkeypatch.setattr(detail_epoch_source_repair, "decision_source", validated_source)
    detail_epoch_promotion.validate_promoted_scene(proof.f.root, proof.model, proof.actual)
    assert seen == [(proof.f.root, "f" * 64)]
    assert proof.model.proposed_source_sha256 == "f" * 64


def test_promotion_rejects_invalid_source_repair(proof, monkeypatch):
    """Resolver rejection must propagate before accepting promotion evidence."""
    from codex_blender_modeler.authoring_policy import detail_epoch_source_repair

    def invalid_repair(*args):
        """Represent exact repair evidence validation failure."""
        raise ValueError("invalid repair evidence")

    monkeypatch.setattr(detail_epoch_source_repair, "decision_source", invalid_repair)
    with pytest.raises(ValueError, match="invalid repair evidence"):
        detail_epoch_promotion.validate_promoted_scene(proof.f.root, proof.model, proof.actual)


@pytest.fixture
def checkpoint(proof):
    """Add synthetic completed base policy evidence, not a native asset run."""
    import json

    from codex_blender_modeler.blender_artifacts import stable_json_digest

    f = proof.f
    plan_sha = (
        __import__("hashlib")
        .sha256((f.root / "workflows/wf-repair/plan.json").read_bytes())
        .hexdigest()
    )
    state = dict(status="completed", workflow_id="wf-repair", job_id="asset", plan_sha256=plan_sha)
    f.write("workflows/wf-repair/state.json", state)
    raw = json.loads((f.root / "authoring_policy/decisions/0002.json").read_bytes())
    raw.update(sequence=3, operation_id="wf-repair", action="author_uv", target_sha256=plan_sha)
    artifact = f.write("authoring_policy/decisions/0003.json", raw)
    f.write(
        "authoring_policy/results/0003.json",
        dict(
            outcome="succeeded",
            decision_sha256=artifact["sha256"],
            result_sha256=stable_json_digest(state),
        ),
    )
    proof.head = artifact["sha256"]
    # The pre-epoch entry is deliberately opaque; the core verifies its full chain.
    f.write("authoring_policy/decisions/0001.json", {})
    return proof


def test_completed_uv_checkpoint_avoids_source_resolver(checkpoint, monkeypatch):
    """Explicit historical source proof never recursively resolves a repair."""
    from codex_blender_modeler.authoring_policy import detail_epoch_source_repair

    def forbidden(*args):
        """Fail if checkpoint re-enters mutable source validation."""
        raise AssertionError("recursive source resolution")

    monkeypatch.setattr(detail_epoch_source_repair, "decision_source", forbidden)
    p = checkpoint
    result = detail_epoch_promotion.validate_uv_checkpoint(
        p.f.root, p.model, p.actual, "a" * 64, 3, p.head
    )
    assert "workflow_state" in result and "promotion_attempt" in result


@pytest.mark.parametrize("fault", ["state", "base_result", "prefix", "source"])
def test_uv_checkpoint_rejects_unfinished_or_changed_evidence(checkpoint, fault):
    """No unfinished workflow, wrong historical source or changed prefix can be repaired."""
    p = checkpoint
    if fault == "state":
        p.f.write("workflows/wf-repair/state.json", {"status": "running"})
    if fault == "base_result":
        p.f.write("authoring_policy/results/0003.json", {"outcome": "failed"})
    with pytest.raises((ValueError, RuntimeError, PermissionError)):
        detail_epoch_promotion.validate_uv_checkpoint(
            p.f.root,
            p.model,
            p.actual,
            "f" * 64 if fault == "source" else "a" * 64,
            3,
            "f" * 64 if fault == "prefix" else p.head,
        )


@pytest.mark.parametrize("fault", [None, "text", "field", "step", "current_step"])
def test_pre_description_completion_digest_is_exact(tmp_path, monkeypatch, fault):
    """Only the real next-action presentation projection may differ from the closed hash."""
    from codex_blender_modeler.authoring_policy import workflow
    from codex_blender_modeler.blender_artifacts import stable_json_digest
    from codex_blender_modeler.orchestration.models import WorkflowState

    before = WorkflowState(
        workflow_id="wf-repair",
        job_id="asset",
        plan_sha256="a" * 64,
        request_sha256="b" * 64,
        status="completed",
        milestone="completed",
        steps=[dict(step_id="revision.promote", status="complete")],
        created_at="2026-11-08T00:00:00Z",
        updated_at="2026-11-08T00:00:00Z",
    )
    monkeypatch.setattr(workflow, "binding", lambda *args: {})
    monkeypatch.setattr(
        workflow, "workflow_status", lambda *args: {"status": "waiting_for_delivery_decision"}
    )
    state = workflow.describe_state(tmp_path, tmp_path / "workflows/wf-repair", before).model_dump(
        mode="json"
    )
    digest = stable_json_digest(before.model_dump(mode="json"))
    if fault == "text":
        state["next_action"] = "forged presentation"
    elif fault == "field":
        state["warnings"] = ["changed"]
    elif fault == "step":
        state["steps"][0]["status"] = "running"
    elif fault == "current_step":
        state["current_step_id"] = "revision.promote"
    assert detail_epoch_promotion._completed_result_matches(
        tmp_path, "wf-repair", state, digest
    ) == (fault is None)
