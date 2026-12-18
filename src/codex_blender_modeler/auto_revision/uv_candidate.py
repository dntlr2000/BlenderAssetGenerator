"""Explicit UV-only equivalence proof; never substitutes for geometric improvement."""

import json
from pathlib import Path

from ..authoring_policy.service import contained
from ..blender_artifacts import stable_json_digest
from ..models import SceneSpec
from ..structural_geometry.mesh_payload_v02 import MeshPayloadV02
from ..surface_detail_atlas import declared_atlas_uv_metrics


def _mesh(root, geometry):
    """Resolve exact explicit mesh arrays without changing source payload bytes."""
    if geometry.get("kind") != "custom_mesh":
        raise ValueError("UV-only comparison requires explicit custom meshes")
    if geometry.get("path"):
        return json.loads(contained(root, geometry["path"]).read_bytes())
    return geometry


def prove_uv_only(root: Path, baseline: SceneSpec, candidate: SceneSpec) -> dict:
    """Require identical non-UV scene state and exact vertices/faces in every changed object."""
    before = baseline.model_dump(mode="json")
    after = candidate.model_dump(mode="json")
    if {k: v for k, v in before.items() if k not in {"objects", "revision_notes"}} != {
        k: v for k, v in after.items() if k not in {"objects", "revision_notes"}
    }:
        raise ValueError("UV-only correction changed camera/material/reference/scene state")
    if [obj["id"] for obj in before["objects"]] != [obj["id"] for obj in after["objects"]]:
        raise ValueError("UV-only correction changed semantic membership/order")
    changed = {}
    for old, new in zip(before["objects"], after["objects"], strict=True):
        if old == new:
            continue
        if {k: v for k, v in old.items() if k != "geometry"} != {
            k: v for k, v in new.items() if k != "geometry"
        }:
            raise ValueError(
                "UV-only correction changed object transform/modifier/material/evidence"
            )
        source = _mesh(root, old["geometry"])
        target = _mesh(root, new["geometry"])
        if source.get("schema_version") not in {None, "0.1.0"} or source.get("payload_kind"):
            raise ValueError("initial UV-only mode requires a plain legacy source mesh")
        options = {"vertices", "faces", "path"}
        if {k: v for k, v in old["geometry"].items() if k not in options} != {
            k: v for k, v in new["geometry"].items() if k not in options
        }:
            raise ValueError("UV-only geometry builder options changed")
        payload = MeshPayloadV02.model_validate_json(json.dumps(target))
        if payload.semantic_id != old["id"]:
            raise ValueError("UV-only payload semantic identity differs")
        from ..workspace import sha256_file

        for dependency in payload.source_hashes:
            if sha256_file(contained(root, dependency.path)) != dependency.sha256:
                raise ValueError("UV-only payload dependency changed")
        if source["vertices"] != target["vertices"] or source["faces"] != target["faces"]:
            raise ValueError("UV-only correction changed geometry/topology/order")
        # The narrow initial mode authors new UVs on existing plain meshes. Non-UV
        # payload effects cannot be introduced through a nominal geometry-path swap.
        if (
            payload.sharp_edges
            or payload.edge_creases
            or payload.bevel_weights
            or payload.custom_attribute_manifest
            or payload.weighted_normal_intent.enabled
            or payload.subdivision_intent.enabled
            or any(item.disposition != "reject" for item in payload.modifier_materialization_policy)
        ):
            raise ValueError("UV-only payload introduces shading or modifier effects")
        # Legacy custom meshes start flat; SceneSpec then applies uniform smoothing.
        # Require the V02 builder to reproduce precisely that same polygon state.
        expected_smooth = old["shade_smooth"]
        expected_mode = "smooth" if expected_smooth else "flat"
        if (
            payload.smoothing_policy.mode != expected_mode
            or payload.smooth_polygon_flags != [expected_smooth] * len(payload.faces)
        ):
            raise ValueError("UV-only payload smoothing differs from baseline SceneSpec")
        if any(not 0 <= coordinate <= 1 for uv in payload.loop_uvs for coordinate in uv):
            raise ValueError("UV-only authored coordinates escape the unit atlas")
        offset = 0
        for face in payload.faces:
            polygon = payload.loop_uvs[offset : offset + len(face)]
            offset += len(face)
            area = (
                abs(
                    sum(
                        polygon[i][0] * polygon[(i + 1) % len(polygon)][1]
                        - polygon[(i + 1) % len(polygon)][0] * polygon[i][1]
                        for i in range(len(polygon))
                    )
                )
                / 2
            )
            if area <= 1e-12:
                raise ValueError("UV-only payload contains a degenerate UV polygon")
        metrics = declared_atlas_uv_metrics(root, new["geometry"], material_id=new["material_id"])
        changed[old["id"]] = {
            "geometry_sha256": stable_json_digest(
                {"vertices": source["vertices"], "faces": source["faces"]}
            ),
            "uv_metrics": metrics,
        }
    if not changed:
        raise ValueError("UV-only correction contains no authored UV change")
    return {
        "schema_version": "0.1.0",
        "geometry_unchanged": True,
        "objects": changed,
        "human_acceptance": False,
        "geometry_improvement_claimed": False,
    }


def verify_uv_inventory(proof: dict, inventory_path: Path) -> None:
    """Match authored Float32 corner/vertex hashes against actual Blender mesh inventory."""
    inventory = json.loads(inventory_path.read_bytes())
    for identifier, evidence in proof["objects"].items():
        matches = [item for item in inventory["objects"] if item.get("cbm_id") == identifier]
        if len(matches) != 1 or matches[0].get("active_uv") != "UVMap":
            raise ValueError("UV-only inventory requires one exact active UVMap object")
        layers = [item for item in matches[0].get("uv_layers", []) if item["name"] == "UVMap"]
        if len(layers) != 1:
            raise ValueError("UV-only inventory layer missing or ambiguous")
        actual, expected = layers[0], evidence["uv_metrics"]
        if any(
            actual.get(key) != expected[key]
            for key in (
                "coordinate_count",
                "non_finite_coordinate_count",
                "vertex_uv_binding_fingerprint",
            )
        ):
            raise ValueError("actual Blender UV corner binding differs from authored payload")


def expected_visual_comparison(decision) -> str:
    """UV preparation is visibly unchanged; geometry and camera keep their old meanings."""
    if decision.comparison_kind == "uv_only":
        return "unchanged"
    return "camera_recalibrated" if decision.comparison_kind == "camera_only" else "improved"


def validate_uv_decision(root, decision):
    """Recompute every UV proof and exact epoch reservation before allowing promotion."""
    from ..authoring_policy.service import parse_decision
    from ..workspace import sha256_file
    from .candidate_review_models import AuthoringUVCandidateDecisionV02

    if not isinstance(decision, AuthoringUVCandidateDecisionV02):
        raise ValueError("UV-only comparison requires its explicit typed decision version")

    def artifact_path(artifact):
        """Resolve and rehash one immutable evidence item in this job."""
        path = contained(root, artifact.path)
        if sha256_file(path) != artifact.sha256:
            raise ValueError("UV-only evidence artifact changed")
        return path

    reservation = parse_decision(artifact_path(decision.epoch_reservation).read_bytes())
    if (
        reservation.schema_version != "0.5.0"
        or reservation.action != "author_uv"
        or reservation.epoch_role != "uv_only"
        or reservation.operation_id != decision.workflow_id
        or reservation.human_approval is not False
    ):
        raise ValueError("UV-only decision lacks its exact UV epoch reservation")
    baseline = SceneSpec.model_validate_json(
        artifact_path(decision.baseline_scene_spec).read_bytes()
    )
    candidate = SceneSpec.model_validate_json(
        artifact_path(decision.candidate_scene_spec).read_bytes()
    )
    proof = prove_uv_only(root, baseline, candidate)
    if json.loads(artifact_path(decision.uv_equivalence).read_bytes()) != proof:
        raise ValueError("UV-only equivalence proof differs from actual payloads")
    verify_uv_inventory(proof, artifact_path(decision.candidate_inventory))
    from ..qa.models import VisualQAReport

    before = VisualQAReport.model_validate_json(
        artifact_path(decision.baseline_qa_report).read_bytes()
    )
    after = VisualQAReport.model_validate_json(
        artifact_path(decision.candidate_qa_report).read_bytes()
    )
    actual_delta = round(
        after.direct_metrics.overall_direct_score - before.direct_metrics.overall_direct_score, 6
    )
    actual_silhouette = round(
        after.direct_metrics.silhouette_iou - before.direct_metrics.silhouette_iou, 6
    )
    if (
        abs(actual_delta - decision.scores.direct_score_delta) > 0.000001
        or abs(actual_silhouette - decision.scores.silhouette_delta) > 0.000001
    ):
        raise ValueError("UV-only declared scores differ from actual paired QA")
    if decision.promotable and (
        abs(decision.scores.direct_score_delta) > 0.000001
        or abs(decision.scores.silhouette_delta) > 0.000001
    ):
        raise ValueError("UV-only promotion requires unchanged fixed-camera QA")
