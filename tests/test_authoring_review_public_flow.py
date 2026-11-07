"""Exercise public visual rejection persistence while mocking only native rendering work."""

import json
from datetime import datetime

import pytest
from PIL import Image
from test_authoring_promotion import _native_diagnostics
from test_candidate_review import _fake_candidate_build, _fake_candidate_qa, _scene

from codex_blender_modeler.authoring_policy import diagnostics, service
from codex_blender_modeler.authoring_policy.models import AuthoringFindingV01
from codex_blender_modeler.auto_revision import candidate_review_service as candidate
from codex_blender_modeler.orchestration import service as orchestration
from codex_blender_modeler.orchestration.models import WorkflowPlan, WorkflowState
from codex_blender_modeler.revision import RevisionOperation, RevisionPlan
from codex_blender_modeler.workspace import create_job, sha256_file


@pytest.fixture
def public_review(tmp_path, monkeypatch):
    """Reach actual public agent review with deterministic fake native outputs and real receipts."""
    monkeypatch.setenv("CBM_WORKSPACE_ROOT", str(tmp_path / "jobs"))
    monkeypatch.setattr(service, "source_digest", lambda: "a" * 64)
    reference = tmp_path / "reference.png"
    Image.new("RGB", (32, 32), "brown").save(reference)
    create_job("public_review_asset", reference, "concept", [])
    root = tmp_path / "jobs/public_review_asset"
    mask = root / "analysis/masks/reference_content.png"
    mask.parent.mkdir(parents=True, exist_ok=True)
    Image.new("L", (32, 32), 255).save(mask)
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
    service.create_mandate(
        root, request="Create this test fixture", reference=root / "input/reference.png"
    )
    state = orchestration.plan_workflow(
        "Correct the fixture volume", job_id=root.name, intent="revise_asset"
    )
    wr = root / "workflows" / state.workflow_id
    plan = WorkflowPlan.model_validate_json((wr / "plan.json").read_bytes())
    author = next(item for item in plan.steps if item.step_id == "revision.author")
    revision = RevisionPlan(
        job_id=root.name,
        base_spec_sha256=sha256_file(canonical),
        request="Synthetic volume correction for persistence regression",
        operations=[
            RevisionOperation(
                op="add",
                target_type="object",
                target_id="demo.profile_house",
                path=["transform", "location", 2],
                value=0.2,
                reason="Exercise the real candidate-review host flow",
            )
        ],
        acceptance_criteria=["Public rejection preserves baseline"],
    )
    service.publish(root / author.outputs[0].path, revision)
    current = next(item for item in state.steps if item.step_id == author.step_id)
    orchestration.complete_workflow_step(
        root.name,
        wr.name,
        author.step_id,
        input_fingerprint=current.input_fingerprint,
        note="Synthetic source, no visual acceptance claim",
    )
    calls = []

    def build(*args, **kwargs):
        """Replace native geometry while retaining real candidate comparison orchestration."""
        calls.append("build")
        return _fake_candidate_build(*args, **kwargs)

    def qa(*args, **kwargs):
        """Replace native images with deterministic contract fixtures, never real asset evidence."""
        calls.append("qa")
        return _fake_candidate_qa(*args, **kwargs)

    def render(*args, **kwargs):
        """Supply the existing four-view image fixture without launching Blender."""
        calls.append("diagnostics")
        return _native_diagnostics(*args, **kwargs)

    def forbidden_native(*args, **kwargs):
        """Fail if any unmocked native path escapes this no-Blender regression."""
        raise AssertionError("No native operation is permitted in the public persistence fixture")

    monkeypatch.setattr(candidate, "_build_candidate_scene", build)
    monkeypatch.setattr(candidate, "run_scene_spec_visual_qa_snapshot", qa)
    monkeypatch.setattr(diagnostics, "run_blender", render)
    monkeypatch.setattr("codex_blender_modeler.blender_runner.run_blender", forbidden_native)
    state = orchestration.resume_workflow(root.name, wr.name, max_host_steps=16)
    assert state.current_step_id == "revision.visual_reading", state.model_dump(mode="json")
    gate = next(item for item in plan.steps if item.step_id == "revision.promotion_approval")
    trial = root / "qa/candidate_reviews" / gate.parameters["trial_id"]
    decision = candidate.validate_candidate_review_decision(
        root, trial / "decision_manifest.json", require_current_sources=True
    )
    service.publish(
        trial / "visual_review.json",
        diagnostics.AuthoringCandidateVisualReviewV01(
            decision=service.artifact(root, trial / "decision_manifest.json"),
            candidate_sha256=decision.candidate_scene_spec.sha256,
            comparison="regressed",
            observations=["Controlled regression disposition for persistence; no artistic claim."],
            findings=[
                AuthoringFindingV01(
                    candidate_sha256=decision.candidate_scene_spec.sha256,
                    evidence=[service.artifact(root, root / decision.candidate_qa_report.path)],
                    strategy="synthetic_volume",
                    defect="fixture_regression",
                    kind="structural",
                    improved=False,
                    regression=True,
                    comparison_conditions_sha256="d" * 64,
                )
            ],
        ),
    )
    current = next(item for item in state.steps if item.step_id == "revision.visual_reading")
    return root, wr, current.input_fingerprint, calls


@pytest.mark.parametrize(
    "crash,replay",
    [
        (None, "resume"),
        ("before_state", "resume"),
        ("before_latest", "resume"),
        ("before_latest", "complete"),
        ("before_latest", "cancel"),
    ],
)
def test_public_rejection_persists_and_recovers_exactly(public_review, monkeypatch, crash, replay):
    """Repair either publication boundary through public calls without new native work or cost."""
    root, wr, fingerprint, calls = public_review
    canonical = (root / "analysis/scene_spec.json").read_bytes()
    usage = service.usage(service.decisions(root, service.load_mandate(root)))
    native_before = list(calls)
    original_write = orchestration.write_json_atomic
    failed = False
    target = wr / "state.json" if crash == "before_state" else root / "workflows/latest.json"

    def inject(path, payload, *args, **kwargs):
        """Interrupt one real atomic write after publishing the exact rejection result."""
        nonlocal failed
        if (
            crash is not None
            and not failed
            and path == target
            and payload.get("status") == "cancelled"
        ):
            failed = True
            raise RuntimeError(f"fixture crash {crash}")
        return original_write(path, payload, *args, **kwargs)

    monkeypatch.setattr(orchestration, "write_json_atomic", inject)
    if crash is None:
        outcome = orchestration.complete_workflow_step(
            root.name,
            wr.name,
            "revision.visual_reading",
            input_fingerprint=fingerprint,
            note="Explicit controlled regression reading",
        )
    else:
        with pytest.raises(RuntimeError, match="fixture crash"):
            orchestration.complete_workflow_step(
                root.name,
                wr.name,
                "revision.visual_reading",
                input_fingerprint=fingerprint,
                note="Explicit controlled regression reading",
            )
        assert failed
        if replay == "complete":
            outcome = orchestration.complete_workflow_step(
                root.name,
                wr.name,
                "revision.visual_reading",
                input_fingerprint=fingerprint,
                note="Recover the exact published rejection",
            )
        elif replay == "cancel":
            outcome = orchestration.cancel_workflow(
                root.name, wr.name, reason="Exact safe recovery"
            )
        else:
            outcome = orchestration.resume_workflow(root.name, wr.name)
    assert outcome.status == "cancelled"
    assert isinstance(outcome.updated_at, datetime)
    persisted = WorkflowState.model_validate_json((wr / "state.json").read_bytes())
    latest = json.loads((root / "workflows/latest.json").read_bytes())
    assert persisted == outcome
    assert latest["status"] == "cancelled"
    assert latest["updated_at"] == outcome.updated_at.isoformat()
    before_files = {
        path: path.read_bytes()
        for path in [
            wr / "state.json",
            root / "workflows/latest.json",
            *sorted((root / "authoring_policy/results").glob("*.json")),
        ]
    }
    assert (
        orchestration.complete_workflow_step(
            root.name,
            wr.name,
            "revision.visual_reading",
            input_fingerprint=fingerprint,
            note="Exact duplicate completion",
        ).status
        == "cancelled"
    )
    assert (
        orchestration.cancel_workflow(root.name, wr.name, reason="Exact no-op cancellation").status
        == "cancelled"
    )
    assert orchestration.resume_workflow(root.name, wr.name).status == "cancelled"
    assert all(path.read_bytes() == payload for path, payload in before_files.items())
    assert service.usage(service.decisions(root, service.load_mandate(root))) == usage
    assert (root / "analysis/scene_spec.json").read_bytes() == canonical
    assert calls == native_before
    assert not (wr / "authoring_gates/revision.promotion_approval.json").exists()


def test_public_cancelled_replay_still_rejects_changed_source(public_review):
    """Persisted rejection does not turn replay into authority for a changed canonical source."""
    root, wr, fingerprint, calls = public_review
    orchestration.complete_workflow_step(
        root.name,
        wr.name,
        "revision.visual_reading",
        input_fingerprint=fingerprint,
        note="Exact rejection before a deliberate test-only stale source",
    )
    state_bytes = (wr / "state.json").read_bytes()
    latest_bytes = (root / "workflows/latest.json").read_bytes()
    native_before = list(calls)
    canonical = root / "analysis/scene_spec.json"
    canonical.write_bytes(canonical.read_bytes() + b"\n")
    with pytest.raises((ValueError, RuntimeError, PermissionError)):
        orchestration.resume_workflow(root.name, wr.name)
    assert (wr / "state.json").read_bytes() == state_bytes
    assert (root / "workflows/latest.json").read_bytes() == latest_bytes
    assert calls == native_before
