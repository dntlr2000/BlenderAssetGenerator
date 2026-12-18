"""Require exact non-UV equivalence and native UV corner evidence for UV-only work."""

import copy
import json
from types import SimpleNamespace

import pytest
from test_aq_v02_geometry import _payload_dict
from test_candidate_review import _scene

from codex_blender_modeler.auto_revision.uv_candidate import (
    expected_visual_comparison,
    prove_uv_only,
    verify_uv_inventory,
)
from codex_blender_modeler.models import SceneSpec
from codex_blender_modeler.structural_geometry.mesh_payload_v02 import canonical_json_sha256


@pytest.fixture
def pair(tmp_path):
    """Construct a fully bound plain cube and one newly authored per-corner UV payload."""
    _, scene = _scene(tmp_path)
    root = tmp_path
    payload = _payload_dict(root)
    identifier = scene.objects[0].id
    material = scene.objects[0].material_id
    payload.update(
        semantic_id=identifier,
        material_slots=[{"slot_index": 0, "material_id": material}],
        polygon_material_indices=[0] * 6,
        custom_attribute_manifest=[],
    )
    for field in ("sharp_edges", "edge_creases", "bevel_weights"):
        payload[field] = []
        payload["source_geometry_intent"][field] = []
    payload["source_geometry_intent"]["material_assignments"] = [
        {"face_group_id": group["id"], "material_id": material} for group in payload["face_groups"]
    ]
    intent = payload["source_geometry_intent"]
    intent["source_intent_sha256"] = canonical_json_sha256(
        {key: value for key, value in intent.items() if key != "source_intent_sha256"}
    )
    path = root / "uv_payload.json"
    path.write_text(json.dumps(payload), encoding="utf-8")
    before = scene.model_dump(mode="json")
    before["objects"] = [before["objects"][0]]
    before["objects"][0]["geometry"] = {
        "kind": "custom_mesh",
        "vertices": copy.deepcopy(payload["vertices"]),
        "faces": copy.deepcopy(payload["faces"]),
    }
    after = copy.deepcopy(before)
    after["objects"][0]["geometry"] = {"kind": "custom_mesh", "path": "uv_payload.json"}
    return SimpleNamespace(root=root, before=before, after=after, payload=payload, path=path)


def prove(pair):
    """Use the same strict SceneSpec JSON path as production candidate evaluation."""
    return prove_uv_only(
        pair.root,
        SceneSpec.model_validate_json(json.dumps(pair.before)),
        SceneSpec.model_validate_json(json.dumps(pair.after)),
    )


def test_exact_uv_proof_and_native_binding(pair):
    """Only an exact realized corner/vertex binding verifies new UV authoring."""
    result = prove(pair)
    assert result["geometry_unchanged"] and not result["geometry_improvement_claimed"]
    identifier, evidence = next(iter(result["objects"].items()))
    inventory = {
        "objects": [
            {
                "cbm_id": identifier,
                "active_uv": "UVMap",
                "uv_layers": [copy.deepcopy(evidence["uv_metrics"])],
            }
        ]
    }
    path = pair.root / "inventory.json"
    path.write_text(json.dumps(inventory), encoding="utf-8")
    verify_uv_inventory(result, path)
    inventory["objects"][0]["uv_layers"][0]["vertex_uv_binding_fingerprint"] = "f" * 64
    path.write_text(json.dumps(inventory), encoding="utf-8")
    with pytest.raises(ValueError, match="corner binding"):
        verify_uv_inventory(result, path)


@pytest.mark.parametrize("change", ["vertex", "face", "material", "transform", "camera"])
def test_uv_scope_rejects_non_uv_changes(pair, change):
    """A UV label cannot permit any geometry, topology, pose or appearance drift."""
    if change == "vertex":
        pair.payload["vertices"][0][0] += 0.01
    elif change == "face":
        pair.payload["faces"][0].reverse()
    elif change == "material":
        pair.after["materials"][0]["roughness"] = 0.19
    elif change == "transform":
        pair.after["objects"][0]["transform"]["location"][0] += 0.01
    else:
        pair.after["camera"]["ortho_scale"] *= 1.01
    pair.path.write_text(json.dumps(pair.payload), encoding="utf-8")
    with pytest.raises(ValueError):
        prove(pair)


@pytest.mark.parametrize("change", ["out_of_range", "degenerate", "effect"])
def test_invalid_uv_or_payload_effects_rejected(pair, change):
    """Invalid UV coordinates and hidden non-UV payload channels fail closed."""
    if change == "out_of_range":
        pair.payload["loop_uvs"][0][0] = 1.1
    elif change == "degenerate":
        pair.payload["loop_uvs"][:4] = [[0.0, 0.0]] * 4
    else:
        pair.payload["smooth_polygon_flags"][0] = True
    pair.path.write_text(json.dumps(pair.payload), encoding="utf-8")
    with pytest.raises(ValueError):
        prove(pair)


def test_visual_result_is_not_geometry_improvement():
    """Legacy geometry/camera meanings remain intact and UV reports unchanged pixels."""
    assert expected_visual_comparison(SimpleNamespace(comparison_kind="uv_only")) == "unchanged"
    assert expected_visual_comparison(SimpleNamespace(comparison_kind="geometry")) == "improved"
    assert (
        expected_visual_comparison(SimpleNamespace(comparison_kind="camera_only"))
        == "camera_recalibrated"
    )


def uv_decision_fixture():
    """Create only a typed contract fixture, not accepted native evidence."""
    artifact = {"path": "fixture.json", "sha256": "a" * 64}
    value = {
        key: artifact
        for key in (
            "revision_plan",
            "baseline_scene_spec",
            "candidate_scene_spec",
            "revision_diff",
            "baseline_blend",
            "candidate_blend",
            "baseline_inventory",
            "candidate_inventory",
            "baseline_validation",
            "candidate_validation",
            "baseline_qa_report",
            "candidate_qa_report",
            "baseline_qa_request",
            "candidate_qa_request",
            "baseline_qa_manifest",
            "candidate_qa_manifest",
            "baseline_authoring_diagnostics",
            "candidate_authoring_diagnostics",
            "uv_equivalence",
            "epoch_reservation",
        )
    }
    value.update(
        schema_version="0.2.0",
        review_kind="authoring_uv_candidate_review_v1",
        comparison_kind="uv_only",
        job_id="fixture",
        trial_id="uv-fixture",
        workflow_id="wf-fixture",
        input_fingerprint="a" * 64,
        source_hashes={"fixture.json": "a" * 64},
        authoring_mandate_sha256="a" * 64,
        candidate_geometry_dependencies={},
        status="not_improved",
        promotable=False,
        evaluated_at="2026-11-08T00:00:00Z",
        scores={
            "baseline_direct_score": 0.5,
            "candidate_direct_score": 0.5,
            "direct_score_delta": 0.0,
            "baseline_silhouette_iou": 0.5,
            "candidate_silhouette_iou": 0.5,
            "silhouette_delta": 0.0,
            "minimum_direct_improvement": 0.0,
        },
    )
    return value


@pytest.mark.parametrize(
    "mutation", [None, "old_schema", "old_kind", "geometry_threshold", "camera"]
)
def test_uv_decision_dispatch_is_explicit(mutation):
    """A legacy kind/version or camera baseline cannot silently enter the new UV gate."""
    from codex_blender_modeler.auto_revision.candidate_review_models import (
        AuthoringUVCandidateDecisionV02,
        parse_authoring_candidate_decision,
    )

    value = uv_decision_fixture()
    if mutation == "old_schema":
        value["schema_version"] = "0.1.0"
    elif mutation == "old_kind":
        value["review_kind"] = "authoring_candidate_review_v1"
    elif mutation == "geometry_threshold":
        value["scores"]["minimum_direct_improvement"] = 0.001
    elif mutation == "camera":
        value["comparison_baseline_scene_spec"] = value["baseline_scene_spec"]
    if mutation is None:
        assert isinstance(
            parse_authoring_candidate_decision(value), AuthoringUVCandidateDecisionV02
        )
    else:
        with pytest.raises(ValueError):
            parse_authoring_candidate_decision(value)


@pytest.mark.parametrize("source_smooth", [False, True])
@pytest.mark.parametrize("target_mode", ["flat", "smooth", "smooth_by_angle"])
def test_uv_smoothing_exactly_inherits_legacy_scene(pair, source_smooth, target_mode):
    """Match both shading directions and reject unsupported angle-derived normals."""
    pair.before["objects"][0]["shade_smooth"] = source_smooth
    pair.after["objects"][0]["shade_smooth"] = source_smooth
    policy = pair.payload["smoothing_policy"]
    policy["mode"] = target_mode
    policy["angle_degrees"] = 30.0 if target_mode == "smooth_by_angle" else None
    pair.payload["smooth_polygon_flags"] = [target_mode != "flat"] * len(pair.payload["faces"])
    intent = pair.payload["source_geometry_intent"]
    intent["smoothing_policy"] = copy.deepcopy(policy)
    intent["source_intent_sha256"] = canonical_json_sha256(
        {key: value for key, value in intent.items() if key != "source_intent_sha256"}
    )
    pair.path.write_text(json.dumps(pair.payload), encoding="utf-8")
    if target_mode == ("smooth" if source_smooth else "flat"):
        assert prove(pair)["geometry_unchanged"]
    else:
        with pytest.raises(ValueError, match="smoothing differs"):
            prove(pair)
