"""Exercise exact agent-authored correction inputs through the Standard skill adapter."""

import json
from pathlib import Path

import pytest
from PIL import Image

from codex_blender_modeler.authoring_policy import service as policy
from codex_blender_modeler.authoring_policy import workflow as authoring_workflow
from codex_blender_modeler.authoring_policy.models import AuthoringRevisionIntentV01
from codex_blender_modeler.orchestration.models import WorkflowRequest, WorkflowState
from codex_blender_modeler.skill_orchestration import service as adapter
from codex_blender_modeler.workspace import sha256_file


@pytest.fixture
def modern(tmp_path, monkeypatch):
    """Plan a real default-profile skill run and supply an authored fixture source."""
    monkeypatch.setenv("CBM_WORKSPACE_ROOT", str(tmp_path / "jobs"))
    monkeypatch.setattr(policy, "source_digest", lambda: "a" * 64)
    reference = tmp_path / "reference.png"
    Image.new("RGB", (32, 32), "gray").save(reference)
    planned = adapter.plan_standard_asset_cycle(
        "Create a finite fixture asset through QA",
        goal="new_asset_to_qa", job_id="skill_intent_asset",
        reference_path=reference, run_id="initial",
    )
    root = tmp_path / "jobs/skill_intent_asset"
    seed = Path(__file__).resolve().parents[1] / "examples/measured_box/scene_spec.seed.json"
    scene = json.loads(seed.read_bytes())
    scene.update(job_id=root.name, mode="concept")
    policy.publish(root / "analysis/scene_spec.json", scene)
    policy.publish(root / "analysis/modeling_plan.json", {
        "schema_version": "0.4.0", "job_id": root.name, "stage": "authored",
        "reference_analysis_path": "analysis/reference_analysis.json",
        "camera_solution_path": "analysis/camera_solution.json",
        "objects": [{"id": "asset.box", "label": "Fixture box", "scope_role": "primary"}],
        "assembly_consistency_policy": "legacy_unbound",
    })
    baseline = root / "agent/baseline.json"
    policy.publish(baseline, scene)
    assert sha256_file(baseline) == sha256_file(root / "analysis/scene_spec.json")
    return root, planned


def intent_path(root, *, purpose="technical_metadata"):
    """Publish fixture agent data; it is neither approval nor automatic visual judgment."""
    value = AuthoringRevisionIntentV01(
        job_id=root.name,
        baseline_scene=policy.artifact(root, root / "agent/baseline.json"),
        purpose=purpose, target_ids=["asset.box"],
        proposed_strategy="bind_observation" if purpose == "technical_metadata" else "basic_paint",
        hypothesis="Supply explicit data for the existing bounded correction path.",
    )
    path = root / f"agent/{purpose}.json"
    policy.publish(path, value)
    return path.relative_to(root).as_posix()


@pytest.mark.parametrize("goal", ["polish_existing_to_qa", "material_refresh_to_qa"])
def test_modern_initial_correction_missing_intent_has_no_side_effect(modern, goal):
    """Missing agent data cannot create a partial child, terminal, reservation or approval."""
    root, _ = modern
    before = {
        p.relative_to(root).as_posix(): sha256_file(p) for p in root.rglob("*") if p.is_file()
    }
    with pytest.raises(ValueError, match="Prepare an exact AuthoringRevisionIntentV01"):
        adapter.plan_standard_asset_cycle(
            "Correct the existing asset", goal=goal, job_id=root.name, run_id="missing",
        )
    assert before == {
        p.relative_to(root).as_posix(): sha256_file(p) for p in root.rglob("*") if p.is_file()
    }


@pytest.mark.parametrize("purpose,expected_stage", [
    ("technical_metadata", "geometry"), ("material_initial", "material"),
])
def test_modern_initial_correction_freezes_explicit_intent(modern, purpose, expected_stage):
    """Actual default-profile planning forwards exact bytes into the paid child request."""
    root, _ = modern
    relative = intent_path(root, purpose=purpose)
    planned = adapter.plan_standard_asset_cycle(
        "Correct the existing fixture through QA", goal="polish_existing_to_qa",
        job_id=root.name, run_id="correction", revision_strategy="manual_guarded",
        authoring_revision_intent_path=relative,
    )
    stage = json.loads((root / planned["state"]["current_stage_binding"]["path"]).read_bytes())
    assert stage["stage_kind"] == expected_stage
    child = root / "workflows" / stage["workflow_id"]
    request = WorkflowRequest.model_validate_json((child / "request.json").read_bytes())
    assert request.authoring_revision_intent is not None
    assert request.authoring_revision_intent.sha256 == sha256_file(root / relative)
    assert (root / request.authoring_revision_intent.path).read_bytes() == (
        root / relative
    ).read_bytes()
    decisions = policy.decisions(root, policy.load_mandate(root))
    assert len(decisions) == 2
    assert decisions[-1].action == (
        "revise_structure" if purpose == "technical_metadata" else "revise_local_material"
    )
    assert not any(root.glob("**/approval.json"))


@pytest.mark.parametrize("purpose,route_status,expected_stage", [
    ("technical_metadata", "revision_required", "geometry"),
    ("material_initial", "material_authoring_required", "material"),
])
def test_modern_continuation_waits_then_uses_supplied_data(
    modern, monkeypatch, purpose, route_status, expected_stage,
):
    """A real bound adapter waits without consuming, then plans one exact successor."""
    root, planned = modern
    _, run_root, plan, state = adapter._load_standard_run(root.name, "initial")
    stage = adapter._current_binding(root, state)
    original = adapter.get_workflow_status
    underlying = WorkflowState.model_validate(planned["current_workflow"]["state"])
    completed = underlying.model_copy(update={"status": "completed", "current_step_id": None})
    actual_status = authoring_workflow.workflow_status

    def fixture_route(job_root, workflow_root, current):
        """Provide a diagnostic fixture at the adapter seam without executing Blender."""
        if workflow_root.name == stage.workflow_id:
            return {"status": route_status, "defect": "fixture_observation"}
        return actual_status(job_root, workflow_root, current)

    def fixture_status(job_id, workflow_id):
        """Project only the completed source child; new successors use their real status."""
        if workflow_id == stage.workflow_id:
            payload = dict(planned["current_workflow"])
            payload["state"] = completed.model_dump(mode="json")
            return payload
        return original(job_id, workflow_id)

    monkeypatch.setattr(authoring_workflow, "workflow_status", fixture_route)
    monkeypatch.setattr(adapter, "get_workflow_status", fixture_status)
    waiting = adapter._continue_authoring_child(root, run_root, plan, state, stage, completed)
    assert waiting.status == "waiting_for_agent"
    adapter._write_standard_state(run_root, waiting)
    before = policy.usage(policy.decisions(root, policy.load_mandate(root)))
    missing = adapter.resume_standard_asset_cycle(root.name, "initial")
    assert missing["status"] == "waiting_for_agent"
    assert "authoring_revision_intent_path" in missing["state"]["next_action"]
    assert policy.usage(policy.decisions(root, policy.load_mandate(root))) == before
    assert not (run_root / "terminal.json").exists()
    relative = intent_path(root, purpose=purpose)
    resumed = adapter.resume_standard_asset_cycle(
        root.name, "initial", max_stage_transitions=1,
        authoring_revision_intent_path=relative,
    )
    child_stage = json.loads(
        (root / resumed["state"]["current_stage_binding"]["path"]).read_bytes()
    )
    assert child_stage["stage_kind"] == expected_stage
    assert len(resumed["state"]["stage_bindings"]) == 2
    child = root / "workflows" / child_stage["workflow_id"]
    request = WorkflowRequest.model_validate_json((child / "request.json").read_bytes())
    assert request.authoring_revision_intent.sha256 == sha256_file(root / relative)
    assert len(policy.decisions(root, policy.load_mandate(root))) == 2
    assert not (run_root / "terminal.json").exists()
    assert not any(root.glob("**/approval.json"))


def test_stale_intent_rejected_before_initial_child_creation(modern):
    """Supplied stale bytes remain an integrity error and never become synthetic correction data."""
    root, _ = modern
    relative = intent_path(root)
    canonical = root / "analysis/scene_spec.json"
    canonical.write_bytes(canonical.read_bytes() + b"\n")
    before = set(root.glob("workflows/*"))
    with pytest.raises(policy.AuthoringBoundaryError, match="stale"):
        adapter.plan_standard_asset_cycle(
            "Correct existing metadata", goal="polish_existing_to_qa", job_id=root.name,
            run_id="stale", authoring_revision_intent_path=relative,
        )
    assert set(root.glob("workflows/*")) == before
    assert not (root / "skill_runs/stale").exists()
    assert len(policy.decisions(root, policy.load_mandate(root))) == 1


def test_explicit_legacy_successor_keeps_policy_even_with_existing_mandate(modern):
    """An opt-out child cannot silently acquire modern authority from another run's mandate."""
    root, _ = modern
    adapter.plan_standard_asset_cycle(
        "Use the existing strict workflow", goal="polish_existing_to_qa", job_id=root.name,
        run_id="legacy", authoring_policy="legacy_interactive", revision_strategy="manual_guarded",
    )
    run_root = root / "skill_runs/legacy"
    before = policy.usage(policy.decisions(root, policy.load_mandate(root)))
    artifact = adapter._plan_child_workflow(
        root, run_root, run_id="legacy", job_id=root.name, ordinal=2,
        request_text="Continue the explicitly legacy material stage", stage_kind="material",
        profile_id="portable_gltf", reason="Policy inheritance regression fixture.",
    )
    stage = json.loads((root / artifact.path).read_bytes())
    assert not (root / "workflows" / stage["workflow_id"] / "authoring_binding.json").exists()
    assert policy.usage(policy.decisions(root, policy.load_mandate(root))) == before
