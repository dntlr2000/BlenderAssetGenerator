"""Opt-in real guarded-build to canonical-QA seams; never artistic acceptance evidence."""

import json
import os
from pathlib import Path

import pytest
from PIL import Image, ImageDraw

from codex_blender_modeler.analysis import analyze_job_reference
from codex_blender_modeler.authoring_policy import service as policy
from codex_blender_modeler.authoring_policy.models import AuthoringRevisionIntentV01
from codex_blender_modeler.authoring_policy.workflow import HOST_COSTS
from codex_blender_modeler.build_provenance import collect_build_provenance
from codex_blender_modeler.materials import create_material_scaffold
from codex_blender_modeler.models import SceneSpec
from codex_blender_modeler.orchestration import service as workflow
from codex_blender_modeler.revision import RevisionOperation, RevisionPlan
from codex_blender_modeler.workspace import create_job, sha256_file


def prepare_native_job(tmp_path, monkeypatch, *, with_material=False, name="native_guarded"):
    """Create one tiny observed concept fixture and its real immutable production mandate."""
    monkeypatch.setenv("CBM_WORKSPACE_ROOT", str(tmp_path / "workspaces"))
    reference = tmp_path / "reference.png"
    image = Image.new("RGB", (128, 128), "white")
    ImageDraw.Draw(image).rectangle((23, 19, 104, 104), fill=(64, 140, 217))
    image.save(reference)
    create_job(name, reference, "concept", [])
    root = tmp_path / "workspaces" / name
    analyze_job_reference(name, provider="basic", projection_hint="ortho")
    (root / "analysis/modeling_plan.json").rename(root / "analysis/modeling_plan.scaffold.json")
    seed_path = Path(__file__).resolve().parents[1] / "examples/measured_box/scene_spec.seed.json"
    raw = json.loads(seed_path.read_bytes())
    raw.update(job_id=name, mode="concept")
    raw["sources"][0]["scale_anchors"] = []
    raw["objects"][0]["tags"] = ["qa_role:primary"]
    raw["camera"]["resolution"] = [128, 128]
    raw["assumptions"] = ["Synthetic contract fixture; no user asset quality claim."]
    spec = SceneSpec.model_validate(raw)
    (root / "analysis/scene_spec.json").write_text(spec.model_dump_json(indent=2))
    policy.publish(root / "analysis/modeling_plan.json", {
        "schema_version": "0.4.0", "job_id": name, "stage": "authored",
        "reference_analysis_path": "analysis/reference_analysis.json",
        "camera_solution_path": "analysis/camera_solution.json",
        "objects": [{"id": "asset.box", "label": "Synthetic box", "scope_role": "primary"}],
        "assembly_consistency_policy": "legacy_unbound",
    })
    if with_material:
        plan = create_material_scaffold(name)
        (root / "analysis/material_plan.json").write_text(
            plan.model_copy(update={"stage": "authored"}).model_dump_json(indent=2)
        )
    policy.create_mandate(
        root, request="Generate the finite synthetic native QA seam fixture",
        reference=root / "input/reference.png",
    )
    return root, spec


def complete_current_agent(root, workflow_id, *, note):
    """Submit the real pending agent artifact through its current input fingerprint."""
    state = workflow.get_workflow_status(root.name, workflow_id)["state"]
    step = next(item for item in state["steps"] if item["step_id"] == state["current_step_id"])
    return workflow.complete_workflow_step(
        root.name, workflow_id, step["step_id"],
        input_fingerprint=step["input_fingerprint"], note=note,
    )


def record_planned_native_cost(root, workflow_id):
    """Freeze the real host plan price and require equality with the existing reservation."""
    wr = root / "workflows" / workflow_id
    plan = json.loads((wr / "plan.json").read_bytes())
    costs = {}
    for step in plan["steps"]:
        if step["execution_mode"] == "host":
            for key, count in HOST_COSTS[step["tool_name"]].items():
                costs[key] = costs.get(key, 0) + count
    binding = json.loads((wr / "authoring_binding.json").read_bytes())
    reservation = json.loads((root / binding["reservation"]).read_bytes())
    assert {key: value for key, value in reservation["cost"].items() if value} == costs
    assert costs["native_calls"] <= 115
    policy.publish(wr / "native-fixture-budget.json", {
        "fixture_only": True, "plan_sha256": sha256_file(wr / "plan.json"),
        "reserved_cost": costs, "maximum_attempts": 2,
        "second_attempt_requires_concrete_failure_correction": True,
        "asset_quality_acceptance": False,
    })
    return plan


@pytest.mark.skipif(
    os.getenv("CBM_RUN_AUTHORING_FLOW_NATIVE") != "1",
    reason="explicit bounded Blender 5.0.1 authoring-flow verification",
)
@pytest.mark.parametrize("with_material", [False, True], ids=["without-material", "valid-material"])
def test_guarded_geometry_reaches_current_mode_qa(tmp_path, monkeypatch, with_material):
    """Run the actual guarded host plan through seven-pass QA with no human approval artifact."""
    root, spec = prepare_native_job(tmp_path, monkeypatch, with_material=with_material)
    canonical = root / "analysis/scene_spec.json"
    before = root / "fixture/baseline.json"
    policy.publish(before, spec.model_dump(mode="json"))
    # Match the frozen baseline bytes exactly rather than normalizing canonical history.
    canonical.write_bytes(before.read_bytes())
    intent = AuthoringRevisionIntentV01(
        job_id=root.name, baseline_scene=policy.artifact(root, before),
        purpose="technical_metadata", target_ids=["asset.box"],
        proposed_strategy="correct_observation_confidence",
        hypothesis="Only evidence confidence changes; build/QA mode consistency is exercised.",
    )
    intent_path = root / "fixture/revision_intent.json"
    policy.publish(intent_path, intent)
    state = workflow.plan_workflow(
        "Correct fixture observation metadata and validate canonical QA",
        job_id=root.name, intent="revise_asset", scope="geometry_only",
        delivery_scope="preview_only", revision_strategy="manual_guarded",
        authoring_policy="improvement_first_v1", request_purpose="production",
        authoring_revision_intent_path=intent_path.relative_to(root).as_posix(),
    )
    plan = record_planned_native_cost(root, state.workflow_id)
    build_modes = [
        step["parameters"].get("material_plan_mode", "current")
        for step in plan["steps"] if step["tool_name"] == "build_scene"
    ]
    assert build_modes == ["scene_spec_only", "current"]
    revision = RevisionPlan(
        job_id=root.name, base_spec_sha256=sha256_file(canonical),
        request="Change observation confidence only for native QA seam testing",
        operations=[RevisionOperation(
            op="set", target_type="object", target_id="asset.box",
            path=["evidence", 0, "confidence"], value=0.98,
            reason="Technical fixture metadata, no visual improvement claimed",
        )], acceptance_criteria=["Actual seven passes evaluate using current-mode provenance"],
    )
    policy.publish(root / "analysis/revision_plan.json", revision)
    complete_current_agent(
        root, state.workflow_id, note="Fixture metadata only; no human acceptance"
    )
    stopped = workflow.resume_workflow(root.name, state.workflow_id, max_host_steps=16)
    assert stopped.status == "waiting_for_agent", stopped.model_dump(mode="json")
    assert stopped.current_step_id == "qa.visual_reading", stopped.model_dump(mode="json")
    wr = root / "workflows" / state.workflow_id
    attempts = [json.loads(path.read_bytes()) for path in wr.glob("attempts/**/*.json")]
    qa_attempt = next(item for item in attempts if item["step_id"] == "qa.run")
    assert qa_attempt["status"] == "succeeded"
    manifests = list((root / "qa/runs").glob("*/render_pass_manifest.json"))
    assert len(manifests) == 1
    manifest = json.loads(manifests[0].read_bytes())
    assert len(manifest["passes"]) == 7
    assert (manifests[0].parent / "visual_qa_report.json").is_file()
    assert not list(wr.glob("approvals/*.json"))
    assert not any(item["phase"] == "portable" for item in plan["steps"])
    policy.publish(wr / "native-fixture-result.json", {
        "fixture_only": True, "blender_required_version": "5.0.1",
        "material_plan_present": with_material,
        "current_provenance": collect_build_provenance(root, root.name),
        "qa_manifest": policy.artifact(root, manifests[0]).model_dump(),
        "state": stopped.model_dump(mode="json"),
        "visual_review": "pending actual image inspection; no human or asset quality acceptance",
    })


@pytest.mark.parametrize("with_material", [False, True])
def test_guarded_native_fixture_preparation_without_blender(tmp_path, monkeypatch, with_material):
    """Exercise real fixture planning and agent completion while forbidding all native effects."""
    class PreparationComplete(Exception):
        """Signal that native execution is the only next operation in this preparation test."""

    def stop_before_native(*args, **kwargs):
        """Stop at the real resume entry after all immutable fixture inputs are ready."""
        raise PreparationComplete

    def forbidden_native(*args, **kwargs):
        """Prevent accidental Blender calls during fixture preparation verification."""
        pytest.fail("native work cannot run during fixture preparation")

    monkeypatch.setattr(workflow, "resume_workflow", stop_before_native)
    monkeypatch.setattr("codex_blender_modeler.blender_runner.run_blender", forbidden_native)
    with pytest.raises(PreparationComplete):
        test_guarded_geometry_reaches_current_mode_qa(tmp_path, monkeypatch, with_material)
