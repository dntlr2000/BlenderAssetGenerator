"""Opt-in paired camera transaction through real host QA; never asset-quality acceptance."""

import json
import os
from pathlib import Path

import pytest
from PIL import Image, ImageChops, ImageDraw
from test_authoring_flow_native import (
    complete_current_agent,
    record_planned_native_cost,
)

from codex_blender_modeler.authoring_policy import service as policy
from codex_blender_modeler.authoring_policy.diagnostics import (
    AuthoringCandidateVisualReviewV01,
    AuthoringQAReviewV01,
)
from codex_blender_modeler.authoring_policy.models import (
    AuthoringCostV01,
    AuthoringFindingV01,
    AuthoringRevisionIntentV01,
)
from codex_blender_modeler.models import SceneSpec
from codex_blender_modeler.orchestration import service as workflow
from codex_blender_modeler.revision import RevisionOperation, RevisionPlan
from codex_blender_modeler.workspace import sha256_file


def prepare_paired_native_job(tmp_path, monkeypatch):
    """Create a real new-request proxy workflow and author its synthetic fixture inputs."""
    monkeypatch.setenv("CBM_WORKSPACE_ROOT", str(tmp_path / "workspaces"))
    reference = tmp_path / "reference.png"
    image = Image.new("RGB", (128, 128), "white")
    ImageDraw.Draw(image).rectangle((23, 19, 104, 104), fill=(64, 140, 217))
    image.save(reference)
    state = workflow.plan_workflow(
        "Generate the finite synthetic paired camera transaction fixture",
        job_id="native_paired", reference_path=reference, intent="new_asset", scope="proxy_only",
        authoring_policy="improvement_first_v1", request_purpose="production",
    )
    root = tmp_path / "workspaces/native_paired"
    plan = record_planned_native_cost(root, state.workflow_id)
    state = workflow.resume_workflow(root.name, state.workflow_id, max_host_steps=1)
    assert state.current_step_id == "geometry.modeling_plan", state.model_dump(mode="json")
    modeling_path = root / "analysis/modeling_plan.json"
    payload = json.loads(modeling_path.read_bytes())
    payload.update(
        stage="authored",
        objects=[{
            "id": "asset.box", "label": "Synthetic box", "scope_role": "primary",
            "assembly_role": "root", "observed": True, "confidence": 1.0,
            "bbox_norm": [23 / 128, 19 / 128, 104 / 128, 104 / 128],
        }],
        assembly_consistency_policy="spatial_v1",
        assembly_frame={
            "root_object_id": "asset.box", "longitudinal_axis": "X", "lateral_axis": "Y",
            "vertical_axis": "Z", "symmetry": "unknown", "evidence_status": "inferred",
            "source_ids": [], "confidence": 0.5, "notes": ["Synthetic inferred frame."],
        },
        assembly_relationships=[],
    )
    modeling_path.write_text(json.dumps(payload))
    complete_current_agent(root, state.workflow_id, note="Synthetic observed box decomposition")
    seed_path = Path(__file__).resolve().parents[1] / "examples/measured_box/scene_spec.seed.json"
    raw = json.loads(seed_path.read_bytes())
    raw.update(job_id=root.name, mode="concept")
    raw["sources"][0]["scale_anchors"] = []
    raw["objects"][0]["tags"] = ["qa_role:primary"]
    raw["camera"]["resolution"] = [128, 128]
    raw["assumptions"] = ["Synthetic transaction fixture; no user asset quality claim."]
    spec = SceneSpec.model_validate(raw)
    (root / "analysis/scene_spec.json").write_text(spec.model_dump_json(indent=2))
    complete_current_agent(root, state.workflow_id, note="Synthetic fixture proxy authored")
    return root, state.workflow_id, plan


def qa_reading(root, workflow_id, *, camera_probe):
    """Bind native pixels to a controlled camera observation without artistic acceptance."""
    wr = root / "workflows" / workflow_id
    plan = json.loads((wr / "plan.json").read_bytes())
    step = next(item for item in plan["steps"] if item["step_id"] == "qa.run")
    run = root / "qa/runs" / step["parameters"]["run_id"]
    manifest = json.loads((run / "render_pass_manifest.json").read_bytes())
    assert len(manifest["passes"]) == 7
    request = json.loads((run / "request.json").read_bytes())
    finding = AuthoringFindingV01(
        candidate_sha256=sha256_file(root / "analysis/scene_spec.json"),
        evidence=[policy.artifact(root, run / "passes/beauty.png")],
        strategy="fixture_initial_camera" if camera_probe else "fixture_camera_probe",
        defect="fixture_camera_assumption",
        kind="camera_assumption" if camera_probe else "quality_satisfied",
        improved=False,
        comparison_conditions_sha256=request["camera_fingerprint"],
    )
    review = AuthoringQAReviewV01(
        scene_sha256=finding.candidate_sha256,
        qa_request=policy.artifact(root, run / "request.json"),
        render_manifest=policy.artifact(root, run / "render_pass_manifest.json"),
        qa_report=policy.artifact(root, run / "visual_qa_report.json"),
        observations=[
            "Synthetic transaction fixture: perturb the inferred camera by 0.05 m. "
            "Check paired same-camera consistency and source/authority binding; "
            "reference likeness is not the fixture objective."
            if camera_probe
            else "Real seven-pass QA evaluates the promoted camera-only source. The camera "
            "transaction is complete; no artistic improvement or human acceptance is asserted."
        ],
        findings=[finding],
    )
    path = wr / "artifacts/authoring/qa_review.json"
    policy.publish(path, review)
    return path


def run_qa_to_reading(root, label):
    """Run the real QA-only planner and host until its explicit agent reading boundary."""
    state = workflow.plan_workflow(
        label,
        job_id=root.name,
        intent="visual_qa",
        scope="qa_only",
        delivery_scope="preview_only",
        authoring_policy="improvement_first_v1",
        request_purpose="production",
    )
    plan = record_planned_native_cost(root, state.workflow_id)
    stopped = workflow.resume_workflow(root.name, state.workflow_id, max_host_steps=16)
    assert stopped.current_step_id == "qa.visual_reading", stopped.model_dump(mode="json")
    assert stopped.status == "waiting_for_agent"
    assert not any(step["phase"] == "portable" for step in plan["steps"])
    return state.workflow_id


@pytest.mark.skipif(
    os.getenv("CBM_RUN_AUTHORING_FLOW_NATIVE") != "1",
    reason="explicit bounded Blender 5.0.1 paired authoring-flow verification",
)
def test_real_camera_finding_to_promotion_and_delivery_boundary(tmp_path, monkeypatch):
    """Exercise native paired comparison, policy promotion and QA without human approval."""
    root, initial_id, initial_plan = prepare_paired_native_job(tmp_path, monkeypatch)
    canonical = root / "analysis/scene_spec.json"
    initial_cost = policy.usage(policy.decisions(root, policy.load_mandate(root)))
    native_cap = initial_cost["native_calls"] + 21
    qa_cap = initial_cost["qa_sets"] + 4
    diagnostic_cap = initial_cost["diagnostic_images"] + 8
    assert native_cap <= 115 and qa_cap <= 7 and diagnostic_cap <= 28
    policy.publish(
        root / "fixture/native-scenario-budget.json",
        {
            "fixture_only": True,
            "native_reserved_cap": native_cap,
            "qa_sets_cap": qa_cap,
            "diagnostic_images_cap": diagnostic_cap,
            "initial_proxy_reserved_cost": initial_cost,
            "paired_candidate_cap": 1,
            "canonical_promotion_cap": 1,
            "delivery_calls_cap": 0,
            "cost_formula": (
                "actual initial proxy plan + setup current build/inspect/validate 3 "
                "+ initial QA 1 + candidate evaluation 10 "
                "+ promotion reserve 6 + final QA 1"
            ),
            "repeat_requires_concrete_failure_and_new_isolated_test_root": True,
            "human_or_artistic_acceptance": False,
        },
    )
    initial = workflow.resume_workflow(root.name, initial_id, max_host_steps=16)
    assert initial.status == "completed", initial.model_dump(mode="json")
    assert not any(step["phase"] == "portable" for step in initial_plan["steps"])
    setup = policy.reserve(
        root,
        operation_id="fixture_initial_geometry",
        action="build",
        target_sha256=sha256_file(canonical),
        current_source_sha256=sha256_file(canonical),
        reason="Native build/inspect/validate prerequisites for the synthetic paired-flow fixture",
        cost=AuthoringCostV01(build=1, inventory=1, native_calls=3),
    )
    workflow._build_scene(root.name, material_plan_mode="current")
    workflow._inspect_scene(root.name)
    workflow._validate_scene(root.name)
    policy.close(
        root, setup, outcome="succeeded", result_sha256=sha256_file(root / "blender/scene.blend")
    )

    first_id = run_qa_to_reading(
        root, "Evaluate the synthetic baseline before the bounded camera probe"
    )
    basis = qa_reading(root, first_id, camera_probe=True)
    complete_current_agent(
        root, first_id, note="Synthetic camera-assumption fixture; no asset acceptance"
    )
    first_state = workflow.resume_workflow(root.name, first_id, max_host_steps=16)
    assert first_state.status == "completed", first_state.model_dump(mode="json")

    before = root / "fixture/camera_baseline.json"
    before.write_bytes(canonical.read_bytes())
    intent = AuthoringRevisionIntentV01(
        job_id=root.name,
        baseline_scene=policy.artifact(root, before),
        basis_review=policy.artifact(root, basis),
        purpose="camera",
        defect="fixture_camera_assumption",
        target_ids=["asset.box"],
        previous_strategy="fixture_initial_camera",
        proposed_strategy="fixture_camera_probe",
        hypothesis="Compare unchanged geometry under the same camera after a 0.05 m perturbation.",
    )
    intent_path = root / "fixture/camera_intent.json"
    policy.publish(intent_path, intent)
    state = workflow.plan_workflow(
        "Apply the controlled synthetic camera probe using an actual paired comparison",
        job_id=root.name,
        intent="revise_asset",
        scope="geometry_only",
        revision_strategy="candidate_review",
        delivery_scope="preview_only",
        authoring_policy="improvement_first_v1",
        request_purpose="production",
        authoring_revision_intent_path=intent_path.relative_to(root).as_posix(),
    )
    plan = record_planned_native_cost(root, state.workflow_id)
    author = next(step for step in plan["steps"] if step["step_id"] == "revision.author")
    revision_path = root / author["outputs"][0]["path"]
    revision = RevisionPlan(
        job_id=root.name,
        base_spec_sha256=sha256_file(canonical),
        request="Controlled camera-only diagnostic; no shape improvement claimed",
        operations=[
            RevisionOperation(
                op="add",
                target_type="camera",
                path=["location", 0],
                value=0.05,
                reason="Verify same-camera paired evaluation without changing authored geometry",
            )
        ],
        acceptance_criteria=["Both sides use the same changed camera and preserve geometry"],
    )
    policy.publish(revision_path, revision)
    complete_current_agent(
        root, state.workflow_id, note="Exact camera-only fixture revision authored"
    )
    stopped = workflow.resume_workflow(root.name, state.workflow_id, max_host_steps=16)
    assert stopped.current_step_id == "revision.visual_reading", stopped.model_dump(mode="json")
    gate = next(step for step in plan["steps"] if step["step_id"] == "revision.promotion_approval")
    trial = root / "qa/candidate_reviews" / gate["parameters"]["trial_id"]
    decision_path = trial / "decision_manifest.json"
    decision = json.loads(decision_path.read_bytes())
    assert decision["comparison_kind"] == "camera_only" and decision["promotable"]
    actual_pixels = []
    for pass_name in ("beauty", "silhouette"):
        a = Image.open(trial / f"baseline/qa/passes/{pass_name}.png").convert("RGB")
        b = Image.open(trial / f"candidate/qa/passes/{pass_name}.png").convert("RGB")
        assert ImageChops.difference(a, b).getbbox() is None
        actual_pixels.append(pass_name)
    candidate_source = decision["candidate_scene_spec"]["sha256"]
    finding = AuthoringFindingV01(
        candidate_sha256=candidate_source,
        evidence=[policy.artifact(root, trial / "candidate/qa/passes/beauty.png")],
        strategy="fixture_camera_probe",
        defect="fixture_camera_assumption",
        kind="quality_satisfied",
        improved=False,
        comparison_conditions_sha256=json.loads((trial / "candidate/qa/request.json").read_bytes())[
            "camera_fingerprint"
        ],
    )
    policy.publish(
        trial / "visual_review.json",
        AuthoringCandidateVisualReviewV01(
            decision=policy.artifact(root, decision_path),
            candidate_sha256=candidate_source,
            comparison="camera_recalibrated",
            observations=[
                "Actual paired beauty and silhouette RGB pixels match under the same new camera. "
                "This synthetic fixture checks camera transaction consistency; "
                "no geometry or artistic improvement is claimed."
            ],
            findings=[finding],
        ),
    )
    complete_current_agent(
        root,
        state.workflow_id,
        note="Actual pixel equality verifies the controlled camera comparison",
    )
    promoted = workflow.resume_workflow(root.name, state.workflow_id, max_host_steps=16)
    assert promoted.status == "completed", promoted.model_dump(mode="json")
    assert sha256_file(canonical) == candidate_source
    assert (trial / "promotion_receipt.json").is_file()
    assert (
        json.loads(before.read_bytes())["objects"] == json.loads(canonical.read_bytes())["objects"]
    )
    assert not (trial / "promotion_approval.json").exists()

    final_id = run_qa_to_reading(root, "Verify seven-pass QA on the policy-promoted camera source")
    qa_reading(root, final_id, camera_probe=False)
    complete_current_agent(
        root, final_id, note="Synthetic camera contract completed; human acceptance remains absent"
    )
    final = workflow.resume_workflow(root.name, final_id, max_host_steps=16)
    assert final.status == "completed", final.model_dump(mode="json")
    summary = workflow.get_workflow_status(root.name, final_id)
    assert summary["authoring_policy"]["status"] == "waiting_for_delivery_decision"
    with pytest.raises(PermissionError, match="delivery decision"):
        workflow.plan_workflow(
            "Attempt fixture delivery without a separate user decision",
            job_id=root.name,
            intent="portable_package",
            scope="portable_only",
        )
    assert not list((root / "workflows").glob("*/approvals/*.json"))
    usage = policy.usage(policy.decisions(root, policy.load_mandate(root)))
    assert usage["native_calls"] <= native_cap and usage["qa_sets"] <= qa_cap
    assert usage["diagnostic_images"] <= diagnostic_cap
    policy.publish(
        root / "fixture/native-paired-result.json",
        {
            "fixture_only": True,
            "source_sha256": policy.source_digest(),
            "baseline": policy.artifact(root, before).model_dump(),
            "promoted_source_sha256": candidate_source,
            "identical_actual_paired_pixels": actual_pixels,
            "promotion": policy.artifact(root, trial / "promotion_receipt.json").model_dump(),
            "reserved_cost": usage,
            "state": final.model_dump(mode="json"),
            "delivery_blocked": True,
            "human_acceptance": False,
            "actual_asset_visual_improvement": "not evaluated by this synthetic mechanism fixture",
        },
    )


def test_paired_native_fixture_full_preparation_without_blender(tmp_path, monkeypatch):
    """Check the complete fixture's public host flow with explicit nonnative boundary outputs."""
    from types import SimpleNamespace

    from test_authoring_promotion import _native_diagnostics
    from test_candidate_review import _fake_candidate_build, _fake_candidate_qa

    from codex_blender_modeler.authoring_policy import diagnostics
    from codex_blender_modeler.auto_revision import candidate_review_service as candidate
    from codex_blender_modeler.workspace import job_dir

    def forbidden_native(*args, **kwargs):
        """Prevent this preparation check from using Blender at any unmocked boundary."""
        pytest.fail("full fixture preparation must not execute Blender")

    def geometry_outputs(script, args, **kwargs):
        """Write clearly synthetic build, inventory and validation outputs for setup/CAS checks."""
        output = Path(args[args.index("--output") + 1])
        output.parent.mkdir(parents=True, exist_ok=True)
        if script == "build_scene.py":
            output.write_bytes(b"nonnative-fixture-blend")
        elif script == "inspect_scene.py":
            output.write_text('{"families": [], "objects": []}')
        elif script == "validate_scene.py":
            output.write_text('{"ok": true}')
        elif script == "render_preview.py":
            Image.new("RGB", (128, 128), (40, 80, 120)).save(output)
        else:
            pytest.fail(f"unexpected preparation native tool: {script}")
        return SimpleNamespace(returncode=0)

    def qa_outputs(*args, **kwargs):
        """Keep same-camera synthetic scores equal while retaining exact QA contracts."""
        result = _fake_candidate_qa(*args, **kwargs)
        report_path = Path(result["visual_qa_report"])
        payload = json.loads(report_path.read_bytes())
        payload["direct_metrics"]["overall_direct_score"] = 0.8
        payload["direct_metrics"]["silhouette_iou"] = 0.8
        report_path.write_text(json.dumps(payload))
        return result

    def canonical_qa(job_id, *, run_id, **kwargs):
        """Supply only the native QA boundary outputs; real planner and receipt checks remain."""
        from codex_blender_modeler.auto_revision.candidate_builder import build_revision_candidates
        from codex_blender_modeler.qa.models import VisualQAReport

        root = job_dir(job_id)
        result = qa_outputs(
            job_id,
            scene_spec_path=root / "analysis/scene_spec.json",
            blend_path=root / "blender/scene.blend",
            run_dir=root / "qa/runs" / run_id,
            run_id=run_id,
        )
        run = root / "qa/runs" / run_id
        (run / "reference_mask_manifest.json").write_text('{"nonnative_fixture": true}')
        report_path = run / "visual_qa_report.json"
        candidates = build_revision_candidates(
            VisualQAReport.model_validate_json(report_path.read_bytes()),
            report_path=report_path,
            scene_spec_path=root / "analysis/scene_spec.json",
        )
        (run / "revision_candidates.json").write_text(candidates.model_dump_json(indent=2))
        return result

    monkeypatch.setattr("codex_blender_modeler.blender_runner.run_blender", forbidden_native)
    monkeypatch.setattr(policy, "source_digest", lambda: "a" * 64)
    monkeypatch.setattr(workflow, "run_blender", geometry_outputs)
    monkeypatch.setattr(workflow, "run_job_visual_qa", canonical_qa)
    monkeypatch.setattr(candidate, "_build_candidate_scene", _fake_candidate_build)
    monkeypatch.setattr(candidate, "run_scene_spec_visual_qa_snapshot", qa_outputs)
    monkeypatch.setattr(candidate, "run_blender", geometry_outputs)
    monkeypatch.setattr(diagnostics, "run_blender", _native_diagnostics)
    test_real_camera_finding_to_promotion_and_delivery_boundary(tmp_path, monkeypatch)
