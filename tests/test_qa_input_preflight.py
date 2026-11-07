"""Reject unscorable reference inputs before spending native build/render work."""

import json

import pytest
from test_visual_qa_service import _job_fixture

from codex_blender_modeler.models import SceneSpec
from codex_blender_modeler.qa import service
from codex_blender_modeler.qa.reference_mask import validate_reference_qa_inputs


def _missing_subject_job(tmp_path, monkeypatch):
    """Make a valid primary-object job whose authored observation bounds are absent."""
    root, _ = _job_fixture(tmp_path, monkeypatch)
    metadata = json.loads((root / "job.json").read_bytes())
    metadata["reference_content_scope"] = "primary_object_only"
    metadata["target_subject"] = "fixture object"
    (root / "job.json").write_text(json.dumps(metadata))
    raw = json.loads((root / "analysis/scene_spec.json").read_bytes())
    for obj in raw["objects"]:
        obj["tags"] = ["qa_role:primary"]
        obj["evidence"] = []
    spec = SceneSpec.model_validate(raw)
    (root / "analysis/scene_spec.json").write_text(spec.model_dump_json())
    return root, spec


@pytest.mark.parametrize("snapshot", [False, True])
def test_missing_subject_bounds_precede_native_render(tmp_path, monkeypatch, snapshot):
    """Canonical and isolated QA reject missing observations without render side effects."""
    root, _ = _missing_subject_job(tmp_path, monkeypatch)

    def forbidden_render(*args, **kwargs):
        """Expose accidental native execution before the cheap input check."""
        pytest.fail("native render called before subject-bounds preflight")

    monkeypatch.setattr(service, "_render_job_qa_passes", forbidden_render)
    monkeypatch.setattr(
        "codex_blender_modeler.blender_artifact_runner.render_scene_qa_passes",
        forbidden_render,
    )
    with pytest.raises(ValueError, match="observed subject evidence bounds"):
        if snapshot:
            service.run_scene_spec_visual_qa_snapshot(
                root.name, scene_spec_path=root / "analysis/scene_spec.json",
                blend_path=root / "scene.blend", run_dir=root / "snapshot", run_id="preflight",
            )
        else:
            service.run_job_visual_qa(root.name, run_id="preflight")
    assert not (root / "snapshot").exists()
    assert not (root / "qa/runs/preflight").exists()


@pytest.mark.parametrize("scope,observation", [
    ("full_reference", None), ("primary_object_only", "observed"),
    ("primary_object_only", "inferred"), ("primary_object_only", "low_confidence"),
    ("primary_object_only", "wrong_source"),
])
def test_subject_preflight_preserves_scope_without_writes(
    tmp_path, monkeypatch, scope, observation,
):
    """Validate actual observed source bounds while preserving full-reference compatibility."""
    root, spec = _missing_subject_job(tmp_path, monkeypatch)
    raw = spec.model_dump(mode="json")
    raw["objects"] = raw["objects"][:1]
    if observation is not None:
        raw["objects"][0]["evidence"] = [{
            "source_id": "wrong" if observation == "wrong_source" else "ref.main",
            "bbox_norm": [0.2, 0.2, 0.6, 0.7],
            "status": "inferred" if observation == "inferred" else "observed",
            "confidence": 0.4 if observation == "low_confidence" else 0.95,
        }]
    spec = SceneSpec.model_validate(raw)
    before = {str(path): path.read_bytes() for path in root.rglob("*") if path.is_file()}

    def validate():
        """Invoke the pure validator against the immutable test inputs."""
        validate_reference_qa_inputs(
            root=root, reference_path=root / "input/reference.png",
            analysis_mask_path=root / "analysis/masks/reference_content.png",
            spec=spec, reference_content_scope=scope,
        )

    if observation in {"inferred", "low_confidence", "wrong_source"}:
        with pytest.raises(ValueError, match="observed subject evidence bounds"):
            validate()
    else:
        validate()
    assert before == {str(path): path.read_bytes() for path in root.rglob("*") if path.is_file()}


def test_subject_extent_preflight_preserves_explicit_v03(tmp_path):
    """Accept exact full-subject extent with only partial observed part boxes, without outputs."""
    from test_reference_subject_extent import _fixture

    fix = _fixture(tmp_path)
    before = {str(path): path.read_bytes() for path in tmp_path.rglob("*") if path.is_file()}
    validate_reference_qa_inputs(
        root=tmp_path, reference_path=fix.reference, analysis_mask_path=fix.source,
        spec=fix.scene, reference_content_scope="primary_object_only", seed_evidence=fix.seed,
    )
    after = {str(path): path.read_bytes() for path in tmp_path.rglob("*") if path.is_file()}
    assert before == after
    with pytest.raises(ValueError, match="unscorable"):
        validate_reference_qa_inputs(
            root=tmp_path, reference_path=fix.reference, analysis_mask_path=fix.source,
            spec=fix.scene, reference_content_scope="primary_object_only",
        )


def test_candidate_pair_checks_both_sources_before_first_build(tmp_path, monkeypatch):
    """A candidate-side preflight failure cannot spend a valid baseline's native build."""
    from codex_blender_modeler.auto_revision import candidate_review_service as candidate
    from codex_blender_modeler.revision import RevisionOperation, RevisionPlan
    from codex_blender_modeler.workspace import sha256_file

    root, spec = _missing_subject_job(tmp_path, monkeypatch)
    metadata = json.loads((root / "job.json").read_bytes())
    metadata["reference_content_scope"] = "full_reference"
    metadata["target_subject"] = None
    (root / "job.json").write_text(json.dumps(metadata))
    canonical = root / "analysis/scene_spec.json"
    original = sha256_file(canonical)
    plan = RevisionPlan(
        job_id=root.name, base_spec_sha256=original, request="Correct fixture location",
        operations=[RevisionOperation(
            op="add", target_type="object", target_id=spec.objects[0].id,
            path=["transform", "location", 2], value=0.1, reason="Fixture correction",
        )], acceptance_criteria=["Fixture comparison only"],
    )
    path = root / "revision.json"
    path.write_text(plan.model_dump_json())
    checked = []

    def preflight(_job, *, spec):
        """Simulate a candidate-only input failure after accepting the comparison baseline."""
        checked.append(spec)
        if len(checked) == 2:
            raise ValueError("candidate-specific unscorable input")

    def forbidden_build(*args, **kwargs):
        """Assert pair preflight completes before either Blender invocation."""
        pytest.fail("native build started before both sides passed preflight")

    monkeypatch.setattr(candidate, "validate_job_visual_qa_inputs", preflight)
    monkeypatch.setattr(candidate, "_build_candidate_scene", forbidden_build)
    with pytest.raises(ValueError, match="candidate-specific"):
        candidate.evaluate_candidate_review(
            root.name, trial_id="pair-preflight", revision_plan_path=path,
            input_fingerprint="a" * 64, workflow_id="wf-preflight",
        )
    assert len(checked) == 2
    assert checked[0].objects[0].transform.location != checked[1].objects[0].transform.location
    assert sha256_file(canonical) == original
    assert not list((root / "qa/candidate_reviews/pair-preflight").glob("*/build"))
