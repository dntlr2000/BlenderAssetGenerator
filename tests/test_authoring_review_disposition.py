"""Keep paid visual nonpasses terminal without creating a human approval boundary."""

import json
from datetime import UTC, datetime
from types import SimpleNamespace

import pytest
from PIL import Image
from test_candidate_review import _scene

from codex_blender_modeler.authoring_policy import (
    diagnostics,
    operation_recovery,
    service,
    workflow,
)
from codex_blender_modeler.auto_revision import candidate_review_service as candidate
from codex_blender_modeler.auto_revision.candidate_review_models import (
    AuthoringCandidateDecisionV01,
)
from codex_blender_modeler.orchestration.models import WorkflowPlan
from codex_blender_modeler.orchestration.service import plan_workflow
from codex_blender_modeler.workspace import create_job, sha256_file


@pytest.fixture
def reviewed(tmp_path, monkeypatch):
    """Bind a genuine paid workflow while isolating the already-validated image reading."""
    monkeypatch.setenv("CBM_WORKSPACE_ROOT", str(tmp_path / "jobs"))
    monkeypatch.setattr(service, "source_digest", lambda: "a" * 64)
    reference = tmp_path / "reference.png"
    Image.new("RGB", (16, 16), "gray").save(reference)
    create_job("review_asset", reference, "concept", [])
    root = tmp_path / "jobs/review_asset"
    _, scene = _scene(tmp_path)
    scene = scene.model_copy(update={"job_id": root.name})
    canonical = root / "analysis/scene_spec.json"
    canonical.write_text(scene.model_dump_json())
    service.publish(
        root / "analysis/modeling_plan.json",
        {
            "schema_version": "0.4.0",
            "job_id": root.name,
            "reference_analysis_path": "analysis/reference_analysis.json",
            "camera_solution_path": "analysis/camera_solution.json",
            "stage": "authored",
            "objects": [{"id": obj.id, "label": obj.id} for obj in scene.objects],
        },
    )
    service.create_mandate(root, request="Create this rock", reference=root / "input/reference.png")
    state = plan_workflow("Correct the rock shape", job_id=root.name, intent="revise_asset")
    wr = root / "workflows" / state.workflow_id
    plan = WorkflowPlan.model_validate_json((wr / "plan.json").read_bytes())
    gate = next(item for item in plan.steps if item.step_id == "revision.promotion_approval")
    trial = root / "qa/candidate_reviews" / gate.parameters["trial_id"]
    trial.mkdir(parents=True)
    (trial / "decision_manifest.json").write_text('{"fixture": "decision"}')
    (trial / "visual_review.json").write_text('{"fixture": "regressed"}')
    decision = AuthoringCandidateDecisionV01.model_construct(
        workflow_id=wr.name,
        trial_id=trial.name,
        job_id=root.name,
        promotable=True,
        comparison_kind="geometry",
        baseline_scene_spec=SimpleNamespace(sha256=sha256_file(canonical)),
        candidate_scene_spec=SimpleNamespace(sha256="c" * 64),
    )
    review = SimpleNamespace(
        comparison="regressed", findings=[SimpleNamespace(kind="structural", regression=True)]
    )
    monkeypatch.setattr(candidate, "validate_candidate_review_decision", lambda *a, **k: decision)
    monkeypatch.setattr(diagnostics, "validate_candidate_visual_review", lambda *a, **k: review)
    states = [
        item.model_copy(update={"status": "complete"})
        if item.step_id == "revision.visual_reading"
        else item
        for item in state.steps
    ]
    state = state.model_copy(
        update={"steps": states, "status": "waiting_for_approval", "current_step_id": gate.step_id}
    )
    return root, wr, plan, state, decision, review


@pytest.mark.parametrize("comparison", ["regressed", "unchanged", "incomparable"])
def test_visual_nonpass_closes_once_without_refund_or_approval(reviewed, comparison):
    """An exact completed regression reading cancels only remaining work and keeps all costs."""
    root, wr, plan, state, _, review = reviewed
    review.comparison = comparison
    before = service.usage(service.decisions(root, service.load_mandate(root)))
    original = (root / "analysis/scene_spec.json").read_bytes()
    settled = workflow.settle_reviewed_candidate(root, wr, plan, state)
    assert settled.status == "cancelled"
    assert settled.current_step_id is None
    reservation = operation_recovery.validate_current_operation(root, wr, require_pending=False)
    result = root / f"authoring_policy/results/{reservation.sequence:04d}.json"
    exact = result.read_bytes()
    assert json.loads(exact)["outcome"] == "candidate_rejected"
    assert workflow.settle_reviewed_candidate(root, wr, plan, settled) == settled
    assert result.read_bytes() == exact
    assert (root / "analysis/scene_spec.json").read_bytes() == original
    assert service.usage(service.decisions(root, service.load_mandate(root))) == before
    assert not (wr / "authoring_gates").exists()


def test_result_before_state_crash_settles_without_second_result(reviewed):
    """Resume the published exact rejection without charging or writing a second result."""
    root, wr, plan, state, _, _ = reviewed
    reservation = operation_recovery.validate_current_operation(root, wr)
    trial = (
        root
        / "qa/candidate_reviews"
        / next(
            item.parameters["trial_id"]
            for item in plan.steps
            if item.step_id == "revision.promotion_approval"
        )
    )
    service.close(
        root,
        reservation,
        outcome="candidate_rejected",
        result_sha256=sha256_file(trial / "visual_review.json"),
    )
    result = root / f"authoring_policy/results/{reservation.sequence:04d}.json"
    original = result.read_bytes()
    assert workflow.settle_reviewed_candidate(root, wr, plan, state).status == "cancelled"
    assert result.read_bytes() == original


def test_successful_or_already_promoted_work_is_not_rejected(reviewed, monkeypatch):
    """Keep positive review promotable and avoid old-baseline checks after promotion."""
    root, wr, plan, state, _, review = reviewed
    review.comparison = "improved"
    review.findings = []
    positive = workflow.settle_reviewed_candidate(root, wr, plan, state)
    assert positive.status == state.status
    assert "Resume this same workflow" in positive.next_action
    assert "No user quality approval is needed" in positive.next_action

    def stale_baseline(*args, **kwargs):
        """Detect an accidental current-baseline check after the promotion boundary."""
        raise AssertionError("completed promotion must not be dispositioned again")

    monkeypatch.setattr(candidate, "validate_candidate_review_decision", stale_baseline)
    completed = state.model_copy(update={"status": "completed", "current_step_id": None})
    assert workflow.settle_reviewed_candidate(root, wr, plan, completed) == completed
    promoting = state.model_copy(update={"current_step_id": "revision.promote"})
    assert workflow.settle_reviewed_candidate(root, wr, plan, promoting) == promoting


@pytest.mark.parametrize("kind", ["integrity", "authority", "recovery_failed"])
def test_hard_findings_cannot_be_downgraded_to_visual_rejection(reviewed, kind):
    """Integrity and authority findings remain hard failures without a fabricated disposition."""
    root, wr, plan, state, _, review = reviewed
    review.findings = [SimpleNamespace(kind=kind, regression=False)]
    with pytest.raises(service.AuthoringBoundaryError, match="integrity|authority|recovery"):
        workflow.settle_reviewed_candidate(root, wr, plan, state)
    assert not list((root / "authoring_policy/results").glob("*.json"))


def test_stale_source_or_mixed_workflow_cannot_close_reservation(reviewed):
    """A matching visual verdict is insufficient when canonical identity or ownership changed."""
    root, wr, plan, state, decision, _ = reviewed
    decision.workflow_id = "another-workflow"
    with pytest.raises(service.AuthoringBoundaryError, match="binding|source|workflow"):
        workflow.settle_reviewed_candidate(root, wr, plan, state)
    assert not list((root / "authoring_policy/results").glob("*.json"))


def test_legacy_and_incomplete_review_do_not_create_disposition(reviewed, monkeypatch):
    """Readouts without an exact completed new-profile review keep their original behavior."""
    root, wr, plan, state, _, _ = reviewed
    incomplete = state.model_copy(
        update={
            "steps": [
                item.model_copy(update={"status": "waiting_for_agent"})
                if item.step_id == "revision.visual_reading"
                else item
                for item in state.steps
            ]
        }
    )
    assert workflow.settle_reviewed_candidate(root, wr, plan, incomplete) == incomplete
    monkeypatch.setattr(workflow, "binding", lambda *_: None)
    assert workflow.settle_reviewed_candidate(root, wr, plan, state) == state


def test_new_profile_instructions_do_not_request_user_promotion(reviewed):
    """The selected policy describes bounded data authoring and automatic nonpass disposal."""
    _, _, plan, _, _, _ = reviewed
    gate = next(item for item in plan.steps if item.step_id == "revision.promotion_approval")
    author = next(item for item in plan.steps if item.step_id == "revision.author")
    assert "exact approval is required" not in " ".join(gate.instructions)
    assert "candidate_rejected" in " ".join(gate.instructions)
    assert "polygon_shell" in " ".join(author.instructions)
    assert "preserve" in " ".join(author.instructions).lower()


def test_resource_capacity_does_not_always_require_unused_switch(reviewed, monkeypatch):
    """A previously used switch does not prevent a later affordable same-strategy correction."""
    root, _, _, _, _, _ = reviewed
    service.reserve(
        root,
        operation_id="already-switched",
        action="revise_structure",
        target_sha256="d" * 64,
        current_source_sha256="e" * 64,
        reason="One prior funded strategy switch",
        cost=service.AuthoringCostV01(),
        strategy_switch=True,
    )
    monkeypatch.setattr(workflow, "continuation", lambda *_: {"strategy_switch": False})
    assert service.status(root)["next_complete_structural_cycle_affordable"]
    monkeypatch.setattr(workflow, "continuation", lambda *_: {"strategy_switch": True})
    assert not service.status(root)["next_complete_structural_cycle_affordable"]


@pytest.fixture
def promoted(reviewed, monkeypatch):
    """Record exact host promotion evidence while keeping Blender/provenance execution mocked."""
    from codex_blender_modeler import build_provenance
    from codex_blender_modeler.auto_revision.candidate_review_models import (
        AuthoringCandidatePromotionReceiptV01,
    )
    from codex_blender_modeler.orchestration.models import ArtifactFreshness

    root, wr, plan, state, decision, review = reviewed
    canonical = root / "analysis/scene_spec.json"
    canonical.write_bytes(canonical.read_bytes() + b"\n")
    decision.candidate_scene_spec = SimpleNamespace(sha256=sha256_file(canonical))
    review.comparison = "improved"
    review.findings = [SimpleNamespace(kind="structural", regression=False)]
    state = state.model_copy(
        update={"status": "completed", "current_step_id": None, "waiting_gate": None}
    )
    (wr / "state.json").write_text(state.model_dump_json())
    reservation = operation_recovery.validate_current_operation(root, wr)
    authority = service.reserve(
        root,
        operation_id=f"{wr.name}.revision.promotion_approval",
        action="promote",
        target_sha256="f" * 64,
        current_source_sha256=decision.baseline_scene_spec.sha256,
        reason="Exact successful fixture promotion",
        cost=service.AuthoringCostV01(),
    )
    trial = root / "qa/candidate_reviews" / decision.trial_id
    artifacts = []
    for name in ("blender/scene.blend", "reports/scene_inventory.json", "reports/validation.json"):
        path = root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(b"{}")
        artifacts.append(service.artifact(root, path).model_dump())
    receipt = AuthoringCandidatePromotionReceiptV01(
        job_id=root.name,
        trial_id=trial.name,
        workflow_id=wr.name,
        decision_sha256=sha256_file(trial / "decision_manifest.json"),
        approval_identity_sha256=sha256_file(
            root / f"authoring_policy/decisions/{authority.sequence:04d}.json"
        ),
        previous_canonical_sha256=decision.baseline_scene_spec.sha256,
        candidate_scene_spec_sha256=decision.candidate_scene_spec.sha256,
        final_canonical_sha256=decision.candidate_scene_spec.sha256,
        final_blend=artifacts[0],
        final_inventory=artifacts[1],
        final_validation=artifacts[2],
        final_build_fingerprint="b" * 64,
        status="promoted",
        promoted_at=datetime.now(UTC),
        policy_decision=service.artifact(
            root, root / f"authoring_policy/decisions/{authority.sequence:04d}.json"
        ).model_dump(),
    )
    service.publish(trial / "promotion_receipt.json", receipt)
    service.close(
        root,
        authority,
        outcome="succeeded",
        result_sha256=decision.candidate_scene_spec.sha256,
    )
    observed_receipt = ArtifactFreshness(
        artifact_id="revision.promotion_receipt",
        path=(trial / "promotion_receipt.json").relative_to(root).as_posix(),
        sha256=sha256_file(trial / "promotion_receipt.json"),
        integrity="valid",
        currency="current",
        verification="partially_verified",
        reason="The exact promotion receipt captured by the completed host step.",
    )
    state = state.model_copy(
        update={
            "steps": [
                item.model_copy(update={"status": "complete", "artifacts": [observed_receipt]})
                if item.step_id == "revision.promote"
                else item
                for item in state.steps
            ]
        }
    )
    (wr / "state.json").write_text(state.model_dump_json())
    service.close(
        root, reservation, outcome="succeeded", result_sha256=sha256_file(wr / "state.json")
    )
    monkeypatch.setattr(
        build_provenance, "collect_build_provenance", lambda *a, **k: {"fingerprint": "b" * 64}
    )
    return root, wr, plan, decision, trial


def test_final_qa_requires_current_successful_promotion_and_single_reservation(promoted):
    """Final QA may consume remaining QA costs once without buying another structural version."""
    root, _, _, decision, _ = promoted
    cost = service.AuthoringCostV01(qa_sets=1, qa_evaluations=1, native_calls=1)
    plan = SimpleNamespace(
        intent="visual_qa",
        steps=[SimpleNamespace(execution_mode="host", tool_name="run_visual_qa")],
    )
    assert workflow.final_qa_for_promoted_source(root, plan, cost)
    service.reserve(
        root,
        operation_id="final-qa",
        action="qa",
        target_sha256="d" * 64,
        current_source_sha256=decision.candidate_scene_spec.sha256,
        reason="Final current-source QA",
        cost=cost,
    )
    assert not workflow.final_qa_for_promoted_source(root, plan, cost)


@pytest.mark.parametrize("mutation", ["canonical", "receipt", "receipt_bytes", "build"])
def test_final_qa_does_not_bypass_stale_promotion(promoted, mutation):
    """A stale current source, receipt or rebuilt artifact cannot bypass correction exhaustion."""
    root, _, _, _, trial = promoted
    path = {
        "canonical": root / "analysis/scene_spec.json",
        "receipt": trial / "promotion_receipt.json",
        "receipt_bytes": trial / "promotion_receipt.json",
        "build": root / "blender/scene.blend",
    }[mutation]
    if mutation == "receipt":
        payload = json.loads(path.read_bytes())
        payload["decision_sha256"] = "d" * 64
        path.write_text(json.dumps(payload))
    else:
        path.write_bytes(path.read_bytes() + b"\n")
    plan = SimpleNamespace(
        intent="visual_qa",
        steps=[SimpleNamespace(execution_mode="host", tool_name="run_visual_qa")],
    )
    with pytest.raises((service.AuthoringBoundaryError, ValueError)):
        workflow.final_qa_for_promoted_source(
            root, plan, service.AuthoringCostV01(qa_sets=1, qa_evaluations=1, native_calls=1)
        )


def test_final_qa_rejects_receipt_hash_as_promotion_result(promoted):
    """The existing promotion result binds canonical bytes, never a substituted receipt digest."""
    root, _, _, _, trial = promoted
    authority = next(
        item
        for item in service.decisions(root, service.load_mandate(root))
        if item.action == "promote"
    )
    result = root / f"authoring_policy/results/{authority.sequence:04d}.json"
    payload = json.loads(result.read_bytes())
    payload["result_sha256"] = sha256_file(trial / "promotion_receipt.json")
    result.write_text(json.dumps(payload))
    plan = SimpleNamespace(
        intent="visual_qa",
        steps=[SimpleNamespace(execution_mode="host", tool_name="run_visual_qa")],
    )
    with pytest.raises(service.AuthoringBoundaryError, match="exact successful"):
        workflow.final_qa_for_promoted_source(
            root, plan, service.AuthoringCostV01(qa_sets=1, qa_evaluations=1, native_calls=1)
        )
