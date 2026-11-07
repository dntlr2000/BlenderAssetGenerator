"""Exercise new policy authority through the existing atomic candidate transaction."""

import json
import os
from types import SimpleNamespace

import pytest
from PIL import Image
from test_candidate_review import _fake_candidate_build, _fake_candidate_qa, _scene

from codex_blender_modeler.authoring_policy import diagnostics, service
from codex_blender_modeler.authoring_policy.workflow import authorize_gate
from codex_blender_modeler.auto_revision import candidate_review_service as candidate
from codex_blender_modeler.models import SceneSpec
from codex_blender_modeler.orchestration.models import WorkflowPlan
from codex_blender_modeler.orchestration.service import plan_workflow
from codex_blender_modeler.revision import RevisionOperation, RevisionPlan
from codex_blender_modeler.workspace import (
    canonical_scene_spec_write_lock,
    create_job,
    replace_scene_spec_if_current,
    sha256_file,
)


def _native_diagnostics(_script, args, **_kwargs):
    """Supply deterministic pixels for transaction tests; native Blender is checked separately."""
    from pathlib import Path

    output = Path(args[args.index("--output-dir") + 1])
    output.mkdir(parents=True)
    for view in ("rear", "top", "end_left", "end_right"):
        Image.new("RGB", (32, 32), "gray").save(output / f"{view}.png")
    (output / "views.json").write_text('{"fixture": true}')
    return SimpleNamespace(returncode=0)


@pytest.mark.parametrize(
    "mode",
    [
        "promote",
        "rollback",
        "crash_resume",
        "camera",
        "mesh_rejected",
        pytest.param(
            "native_camera",
            marks=pytest.mark.skipif(
                os.getenv("CBM_RUN_AUTHORING_POLICY_BLENDER") != "1",
                reason="opt-in Blender 5.0.1 policy check",
            ),
        ),
    ],
)
def test_policy_promotion_uses_native_cas_without_user_approval(tmp_path, monkeypatch, mode):
    """Check real CAS/rollback; the opt-in variant also builds, renders and reopens in Blender."""
    native = mode == "native_camera"
    camera = mode in {"camera", "native_camera"}
    monkeypatch.setenv("CBM_WORKSPACE_ROOT", str(tmp_path / "w"))
    if not native:
        monkeypatch.setattr(service, "source_digest", lambda: "a" * 64)
    reference = tmp_path / "reference.png"
    reference_image = Image.new("RGB", (32, 32), "white" if native else "brown")
    if native:
        reference_image.paste("brown", (8, 8, 24, 24))
    reference_image.save(reference)
    create_job("policy_promotion", reference, "concept", [])
    root = tmp_path / "w/policy_promotion"
    if native:
        from codex_blender_modeler.analysis import analyze_job_reference

        # The native QA fixture needs the same reference mask as a real authoring workflow.
        analyze_job_reference(root.name, provider="basic", projection_hint="ortho")
        (root / "analysis/modeling_plan.json").rename(root / "analysis/modeling_plan.scaffold.json")
    else:
        # Mock native QA still needs valid inputs for the real pre-native scope check.
        mask = root / "analysis/masks/reference_content.png"
        mask.parent.mkdir(parents=True, exist_ok=True)
        Image.new("L", (32, 32), 255).save(mask)
    _, seed = _scene(tmp_path)
    seed = seed.model_copy(update={"job_id": root.name})
    if native:
        seed = seed.model_copy(
            update={"camera": seed.camera.model_copy(update={"resolution": (128, 128)})}
        )
    canonical = root / "analysis/scene_spec.json"
    canonical.write_text(seed.model_dump_json(indent=2))
    baseline = sha256_file(canonical)
    service.publish(
        root / "analysis/modeling_plan.json",
        {
            "schema_version": "0.4.0",
            "job_id": root.name,
            "reference_analysis_path": "analysis/reference_analysis.json",
            "camera_solution_path": "analysis/camera_solution.json",
            "stage": "authored",
            "objects": [{"id": obj.id, "label": obj.id} for obj in seed.objects],
        },
    )
    service.create_mandate(root, request="Create this beam", reference=root / "input/reference.png")
    if camera:
        monkeypatch.setattr(
            "codex_blender_modeler.authoring_policy.workflow.continuation",
            lambda _root: {"status": "revision_required", "camera_change_required": True},
        )
    state = plan_workflow("Raise the house volume", job_id=root.name, intent="revise_asset")
    workflow = root / "workflows" / state.workflow_id
    plan = WorkflowPlan.model_validate_json((workflow / "plan.json").read_bytes())
    gate = next(item for item in plan.steps if item.step_id == "revision.promotion_approval")
    trial_id = gate.parameters["trial_id"]
    revision_path = workflow / "revision-fixture.json"
    revision = RevisionPlan(
        job_id=root.name,
        base_spec_sha256=baseline,
        request="Raise the house volume",
        operations=[
            RevisionOperation(
                op="add",
                target_type="object",
                target_id="demo.profile_house",
                path=["transform", "location", 2],
                value=0.2,
                reason="Correct observed volume",
            )
        ],
        acceptance_criteria=["Volume improves"],
    )
    if camera:
        revision = revision.model_copy(
            update={
                "operations": [
                    RevisionOperation(
                        op="add",
                        target_type="camera",
                        path=["location", 0],
                        value=0.1,
                        reason="Recalibrate an inferred camera without altering geometry",
                    )
                ]
            }
        )
    revision_path.write_text(revision.model_dump_json(indent=2))

    def build_fixture(job_root, spec, output):
        """Keep a failed native validation as evidence for the correction route."""
        paths = _fake_candidate_build(job_root, spec, output)
        if mode == "mesh_rejected" and spec.parent.name == "candidate":
            paths[2].write_text('{"ok": false, "errors": ["invalid candidate mesh"]}')
            raise RuntimeError("candidate native validation failed")
        return paths

    def qa_fixture(*args, **kwargs):
        """Keep both same-geometry camera comparisons numerically identical."""
        from pathlib import Path

        result = _fake_candidate_qa(*args, **kwargs)
        if camera:
            path = Path(result["visual_qa_report"])
            payload = json.loads(path.read_bytes())
            payload["direct_metrics"]["overall_direct_score"] = 0.8
            payload["direct_metrics"]["silhouette_iou"] = 0.8
            path.write_text(json.dumps(payload))
        return result

    if not native:
        monkeypatch.setattr(candidate, "_build_candidate_scene", build_fixture)
        monkeypatch.setattr(candidate, "run_scene_spec_visual_qa_snapshot", qa_fixture)
        monkeypatch.setattr(diagnostics, "run_blender", _native_diagnostics)
    if mode == "mesh_rejected":
        from codex_blender_modeler.authoring_policy.workflow import continuation

        with pytest.raises(RuntimeError, match="native validation failed"):
            candidate.evaluate_candidate_review(
                root.name,
                trial_id=trial_id,
                revision_plan_path=revision_path,
                input_fingerprint="c" * 64,
                workflow_id=state.workflow_id,
            )
        assert sha256_file(canonical) == baseline
        assert continuation(root)["status"] == "revision_required"
        assert service.status(root)["used"]["structural_revisions"] == 1
        return
    decision = candidate.evaluate_candidate_review(
        root.name,
        trial_id=trial_id,
        revision_plan_path=revision_path,
        input_fingerprint="c" * 64,
        workflow_id=state.workflow_id,
    )
    trial = root / "qa/candidate_reviews" / trial_id
    service.publish(
        trial / "visual_review.json",
        diagnostics.AuthoringCandidateVisualReviewV01(
            decision=service.artifact(root, trial / "decision_manifest.json"),
            candidate_sha256=decision.candidate_scene_spec.sha256,
            comparison="camera_recalibrated" if camera else "improved",
            observations=["Fixture paired shape improvement; not actual asset quality evidence"],
            findings=[],
        ),
    )
    assert authorize_gate(root, workflow, gate, "c" * 64)
    assert not (trial / "promotion_approval.json").exists()
    calls = 0

    def rebuild(job_root, _job_id):
        """Fail one native rebuild to exercise the real canonical rollback transaction."""
        nonlocal calls
        calls += 1
        if mode == "rollback" and calls == 1:
            raise RuntimeError("native rebuild fixture failure")
        paths = [
            job_root / name
            for name in (
                "blender/scene.blend",
                "reports/scene_inventory.json",
                "reports/validation.json",
            )
        ]
        for path in paths:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(b"{}")
        return tuple(paths)

    if not native:
        monkeypatch.setattr(candidate, "_rebuild_canonical", rebuild)
    if mode == "crash_resume":
        with canonical_scene_spec_write_lock(root.name, "orphan-fixture"):
            replace_scene_spec_if_current(
                root.name,
                root / decision.candidate_scene_spec.path,
                expected_current_sha256=baseline,
                expected_candidate_sha256=decision.candidate_scene_spec.sha256,
                lock_owner_id="orphan-fixture",
            )
        candidate.recover_failed_candidate_review_promotion(
            root.name,
            trial_id,
            workflow_id=state.workflow_id,
            decision_sha256=sha256_file(trial / "decision_manifest.json"),
        )
    elif mode == "rollback":
        with pytest.raises(RuntimeError, match="baseline was restored"):
            with canonical_scene_spec_write_lock(root.name, state.workflow_id):
                candidate.promote_candidate_review(
                    root.name, trial_id, workflow_id=state.workflow_id
                )
    else:
        with canonical_scene_spec_write_lock(root.name, state.workflow_id):
            candidate.promote_candidate_review(root.name, trial_id, workflow_id=state.workflow_id)
    receipt = json.loads((trial / "promotion_receipt.json").read_bytes())
    assert receipt["human_approval"] is False
    assert receipt["status"] == ("promoted" if mode == "promote" or camera else "rolled_back")
    assert sha256_file(canonical) == (
        decision.candidate_scene_spec.sha256 if mode == "promote" or camera else baseline
    )
    with pytest.raises((FileExistsError, PermissionError, ValueError)):
        candidate.promote_candidate_review(root.name, trial_id, workflow_id=state.workflow_id)
    assert not (trial / "promotion_approval.json").exists()
    assert (
        service.status(root)["used"][
            "local_material_revisions" if camera else "structural_revisions"
        ]
        == 1
    )
    SceneSpec.model_validate_json(canonical.read_bytes())
    if native:
        # Delivery denial is checked after an actual source-preserving render/promotion cycle.
        with pytest.raises(PermissionError, match="delivery"):
            plan_workflow("Package this fixture", job_id=root.name, intent="portable_package")
