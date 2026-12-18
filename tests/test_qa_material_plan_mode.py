"""Explicit structural QA mode is hash-bound and never masquerades as current material QA."""

import json
from pathlib import Path

import pytest
from test_visual_qa import _pass_records, _rectangle_image

from codex_blender_modeler.build_provenance import collect_build_provenance
from codex_blender_modeler.qa import request as api
from codex_blender_modeler.qa.camera_fingerprint import camera_fingerprint
from codex_blender_modeler.qa.models import RenderPassManifest
from codex_blender_modeler.workspace import sha256_file


def test_neutral_request_ignores_stale_material_plan_but_binds_exact_mode(tmp_path):
    """Neutral structural inputs omit old atlas recipes explicitly, not by weakening current QA."""
    seed = Path(__file__).resolve().parents[1] / "examples/geometry_showcase/scene_spec.seed.json"
    scene = tmp_path / "analysis/scene_spec.json"
    scene.parent.mkdir()
    scene.write_bytes(seed.read_bytes())
    (scene.parent / "material_plan.json").write_text("not a valid material plan")
    with pytest.raises((ValueError, RuntimeError)):
        collect_build_provenance(tmp_path, "geometry_showcase", scene_spec_path=scene)
    provenance = collect_build_provenance(
        tmp_path, "geometry_showcase", scene_spec_path=scene, material_plan_mode="scene_spec_only"
    )
    assert provenance["material_plan_mode"] == "scene_spec_only"
    assert provenance["material_plan_sha256"] is None
    image = tmp_path / "image.png"
    _rectangle_image(image)
    manifest = RenderPassManifest(
        job_id="geometry_showcase",
        run_id="neutral",
        material_plan_mode="scene_spec_only",
        scene_spec_sha256=sha256_file(scene),
        camera_fingerprint=camera_fingerprint(scene),
        build_fingerprint=provenance["fingerprint"],
        blender_version="fixture",
        render_engine="fixture",
        render_device="fixture",
        resolution=(100, 80),
        passes=_pass_records(image.name, width=100, height=80, sha256=sha256_file(image)),
    )
    path = tmp_path / "manifest.json"
    path.write_text(manifest.model_dump_json())
    request = api.create_visual_qa_request(
        job_id="geometry_showcase",
        run_id="neutral",
        mode="concept",
        reference_path=image,
        reference_mask_path=image,
        preview_path=image,
        render_pass_manifest_path=path,
        scene_spec_path=scene,
        material_plan_mode="scene_spec_only",
    )
    assert json.loads(request.model_dump_json())["material_plan_mode"] == "scene_spec_only"
    api.validate_visual_qa_request(
        request, scene_spec_path=scene, material_plan_mode="scene_spec_only"
    )
    with pytest.raises(ValueError, match="explicit validation scope"):
        api.validate_visual_qa_request(request, scene_spec_path=scene)
    forged = request.model_copy(update={"material_plan_mode": "current"})
    with pytest.raises(ValueError, match="render manifest"):
        api.validate_visual_qa_request(
            forged, scene_spec_path=scene, validate_build_fingerprint=False
        )


def test_legacy_material_mode_serialization_unchanged():
    """Default current mode is omitted so historical evidence keeps its serialized meaning."""
    m = RenderPassManifest(
        job_id="fixture",
        scene_spec_sha256="a" * 64,
        camera_fingerprint="b" * 64,
        build_fingerprint="c" * 64,
        blender_version="fixture",
        render_engine="fixture",
        render_device="fixture",
        resolution=(64, 64),
        passes=_pass_records("pass.png", width=64, height=64),
    )
    assert "material_plan_mode" not in m.model_dump(mode="json")
    with pytest.raises(ValueError):
        RenderPassManifest.model_validate({**m.model_dump(), "material_plan_mode": "silent_bypass"})


def test_render_runner_forwards_neutral_mode_and_keeps_manifest_binding(tmp_path, monkeypatch):
    """Mock native rendering only to verify the real runner's exact mode/provenance wiring."""
    from codex_blender_modeler import blender_artifact_runner as runner

    scene = tmp_path / "scene.json"
    blend = tmp_path / "scene.blend"
    scene.write_text("{}")
    blend.write_bytes(b"synthetic")
    path = tmp_path / "manifest.json"
    seen = {}
    monkeypatch.setattr(runner, "job_dir", lambda job: tmp_path)

    def collect(*args, **kwargs):
        """Record requested provenance mode without authoring real Blender evidence."""
        seen["mode"] = kwargs["material_plan_mode"]
        return {
            "scene_spec_sha256": "a" * 64,
            "camera_fingerprint": "b" * 64,
            "fingerprint": "c" * 64,
        }

    def render(script, args, **kwargs):
        """Publish an explicitly synthetic response for transport tests only."""
        seen["args"] = args
        manifest = RenderPassManifest(
            job_id="fixture",
            material_plan_mode="scene_spec_only",
            scene_spec_sha256="a" * 64,
            camera_fingerprint="b" * 64,
            build_fingerprint="c" * 64,
            blender_version="fixture",
            render_engine="fixture",
            render_device="fixture",
            resolution=(64, 64),
            passes=_pass_records("pass.png", width=64, height=64),
        )
        path.write_text(manifest.model_dump_json())

    monkeypatch.setattr(runner, "collect_build_provenance", collect)
    monkeypatch.setattr(runner, "run_blender", render)
    result = runner.render_scene_qa_passes(
        "fixture",
        scene_spec_path=scene,
        blend_path=blend,
        output_dir=tmp_path / "passes",
        manifest_path=path,
        material_plan_mode="scene_spec_only",
    )
    assert seen["mode"] == result.material_plan_mode == "scene_spec_only"
    assert seen["args"][seen["args"].index("--material-plan-mode") + 1] == "scene_spec_only"
