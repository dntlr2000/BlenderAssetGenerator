"""Explicit exterior geometry plus UV scope, native health, and paired visual promotion gates."""

import json
from pathlib import Path

from ..authoring_policy.service import contained
from ..blender_artifacts import stable_json_digest
from ..models import SceneSpec
from ..structural_geometry.mesh_payload_v02 import MeshPayloadV02
from ..surface_detail_atlas import declared_atlas_uv_metrics
from ..workspace import sha256_file


def validate_bevel_reduction(prior, candidate_modifiers, identifier, epoch):
    """Allow one explicitly contracted bevel width reduction, with every other setting frozen."""
    import math

    declared = getattr(epoch.scope, "bevel_width_reductions", {})
    if identifier not in declared or identifier not in epoch.scope.structural_targets:
        raise ValueError("exterior detail bevel reduction is not declared")
    old = prior["modifiers"]
    indexes = [i for i, item in enumerate(old) if item["kind"] == "bevel"]
    width = declared[identifier]
    if len(indexes) != 1 or isinstance(width, bool) or not math.isfinite(width):
        raise ValueError("exterior detail requires one finite unambiguous bevel reduction")
    index = indexes[0]
    if not 0 < width <= old[index]["width"]:
        raise ValueError("exterior detail bevel width must be positive and nonincreasing")
    expected = [dict(item) for item in old]
    expected[index]["width"] = width
    if candidate_modifiers != expected:
        raise ValueError("exterior detail changed undeclared modifier fields or exact bevel width")
    return index


def validate_bevel_operation(operation, baseline, epoch):
    """Accept only indexed width assignment, never whole-stack or implicit modifier replacement."""
    old = next((o for o in baseline.objects if o.id == operation.target_id), None)
    if old is None or operation.op != "set":
        raise ValueError("exterior detail bevel operation target or kind differs")
    prior = old.model_dump(mode="json")
    expected = [dict(item) for item in prior["modifiers"]]
    indexes = [i for i, item in enumerate(expected) if item["kind"] == "bevel"]
    if len(indexes) != 1 or operation.path != ["modifiers", indexes[0], "width"]:
        raise ValueError("exterior detail bevel operation must target its sole existing width")
    expected[indexes[0]]["width"] = operation.value
    validate_bevel_reduction(prior, expected, old.id, epoch)


def validate_quality_revision_plan(plan, baseline, epoch):
    """Allow bounded geometry replacements and exact declared object additions only."""
    if len(plan.operations) > 24:
        raise ValueError("exterior detail permits at most 24 bounded operations")
    existing = {obj.id for obj in baseline.objects}
    allowed = set(epoch.scope.structural_targets)
    added = set(epoch.scope.added_object_ids)
    for operation in plan.operations:
        if operation.target_type == "object":
            if (
                operation.target_id not in existing & allowed
                or operation.op != "set"
                or operation.path[0] not in {"geometry", "modifiers"}
            ):
                raise ValueError("exterior detail operation exceeds targeted geometry scope")
            if operation.path[0] == "modifiers":
                validate_bevel_operation(operation, baseline, epoch)
        elif (
            operation.target_type == "scene"
            and operation.op == "append"
            and operation.path == ["objects"]
        ):
            values = operation.value if isinstance(operation.value, list) else [operation.value]
            if not values or any(
                not isinstance(v, dict) or v.get("id") not in added for v in values
            ):
                raise ValueError("exterior detail addition is not explicitly declared")
        else:
            raise ValueError("exterior detail cannot alter camera/material/global state")


def prove_quality_scope(root: Path, baseline: SceneSpec, candidate: SceneSpec, epoch) -> dict:
    """Prove exact exterior-only scene scope and strict explicit topology/UV payload health."""
    if epoch.schema_version != "0.5.0":
        raise ValueError("exterior detail requires its explicit quality epoch version")
    before, after = baseline.model_dump(mode="json"), candidate.model_dump(mode="json")
    if {k: v for k, v in before.items() if k not in {"objects", "revision_notes"}} != {
        k: v for k, v in after.items() if k not in {"objects", "revision_notes"}
    }:
        raise ValueError("exterior detail changed camera/material/reference/global state")
    old = {obj["id"]: obj for obj in before["objects"]}
    new = {obj["id"]: obj for obj in after["objects"]}
    added = set(epoch.scope.added_object_ids)
    targets = set(epoch.scope.structural_targets)
    if not targets.issubset(old) or added & old.keys() or set(new) != set(old) | added:
        raise ValueError("exterior detail semantic membership differs from exact declaration")
    if [o["id"] for o in after["objects"] if o["id"] in old] != list(old):
        raise ValueError("exterior detail reordered existing semantic objects")
    changed = []
    objects = {}
    for identifier, obj in new.items():
        prior = old.get(identifier)
        if prior is not None:
            if identifier not in targets and obj != prior:
                raise ValueError("exterior detail changed an undeclared object")
            ignored = {"geometry"}
            if identifier in getattr(epoch.scope, "bevel_width_reductions", {}):
                validate_bevel_reduction(prior, obj["modifiers"], identifier, epoch)
                ignored.add("modifiers")
            if {k: v for k, v in obj.items() if k not in ignored} != {
                k: v for k, v in prior.items() if k not in ignored
            }:
                raise ValueError("exterior detail changed transform/modifier/material/evidence")
        elif obj["material_id"] not in epoch.scope.material_targets:
            raise ValueError("exterior detail new object uses undeclared material")
        if prior != obj:
            changed.append(identifier)
        if identifier not in targets | added:
            continue
        geometry = obj["geometry"]
        if geometry.get("kind") != "custom_mesh" or not geometry.get("path"):
            raise ValueError("exterior detail targets require path-backed strict V02 meshes")
        path = contained(root, geometry["path"])
        payload = MeshPayloadV02.model_validate_json(path.read_bytes())
        payload.assert_compilable()
        if (
            payload.sharp_edges
            or payload.edge_creases
            or payload.bevel_weights
            or payload.custom_attribute_manifest
            or payload.weighted_normal_intent.enabled
            or payload.subdivision_intent.enabled
            or any(item.disposition != "reject" for item in payload.modifier_materialization_policy)
        ):
            raise ValueError("exterior detail payload introduces undeclared modifier effects")
        if (
            {slot.material_id for slot in payload.material_slots} != {obj["material_id"]}
            or len(payload.material_slots) != 1
            or any(index != 0 for index in payload.polygon_material_indices)
        ):
            raise ValueError("exterior detail payload changed material identity")
        expected_smooth = obj["shade_smooth"]
        if payload.smoothing_policy.mode != (
            "smooth" if expected_smooth else "flat"
        ) or payload.smooth_polygon_flags != [expected_smooth] * len(payload.faces):
            raise ValueError("exterior detail payload conflicts with object smoothing")
        if payload.semantic_id != identifier:
            raise ValueError("exterior detail mesh semantic identity differs")
        if payload.source_geometry_intent.topology_profile != "static_prop_closed":
            raise ValueError("exterior detail requires closed exterior topology")
        if any(not 0 <= coordinate <= 1 for uv in payload.loop_uvs for coordinate in uv):
            raise ValueError("exterior detail UV coordinates escape the unit atlas")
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
                raise ValueError("exterior detail has a degenerate UV polygon")
        for dependency in payload.source_hashes:
            if sha256_file(contained(root, dependency.path)) != dependency.sha256:
                raise ValueError("exterior detail mesh dependency changed")
        objects[identifier] = {
            "payload_sha256": sha256_file(path),
            "vertices": len(payload.vertices),
            "polygons": len(payload.faces),
            "uv_metrics": declared_atlas_uv_metrics(root, geometry, material_id=obj["material_id"]),
        }
    if not changed:
        raise ValueError("exterior detail candidate contains no change")
    return dict(
        schema_version="0.1.0",
        comparison_kind="exterior_detail_improved",
        existing_ids=list(old),
        added_ids=sorted(added),
        changed_ids=sorted(changed),
        all_ids=sorted(new),
        objects=objects,
        visible_features=list(epoch.scope.visible_features),
        hidden_interior_authorized=False,
        human_acceptance=False,
        baseline_sha256=stable_json_digest(before),
        candidate_sha256=stable_json_digest(after),
    )


def verify_quality_inventory(proof, inventory_path, validation_path):
    """Match native semantic membership, mesh counts, UV bindings and degenerate-face checks."""
    from .uv_candidate import verify_uv_inventory

    inventory = json.loads(inventory_path.read_bytes())
    validation = json.loads(validation_path.read_bytes())
    if validation.get("ok") is not True:
        raise ValueError("exterior detail native mesh validation failed")
    native = [o for o in inventory["objects"] if o.get("cbm_id")]
    identifiers = [o["cbm_id"] for o in native]
    if len(identifiers) != len(set(identifiers)) or set(identifiers) != set(proof["all_ids"]):
        raise ValueError("exterior detail native semantic inventory differs")
    by_id = {o["cbm_id"]: o for o in native}
    for identifier, expected in proof["objects"].items():
        actual = by_id[identifier]
        if (
            actual.get("type") != "MESH"
            or actual.get("vertices") != expected["vertices"]
            or actual.get("polygons") != expected["polygons"]
        ):
            raise ValueError("exterior detail native mesh counts differ")
        topology = actual.get("polygon_topology", {})
        if any(
            topology.get(side, {}).get("degenerate_faces") != 0
            for side in ("authored", "evaluated")
        ):
            raise ValueError("exterior detail native topology is missing or degenerate")
    verify_uv_inventory(proof, inventory_path)


def validate_quality_decision(root, decision):
    """Recompute exact V06-funded scope, native proof and nonregression from immutable evidence."""
    from ..authoring_policy.detail_epoch import parse_detail_epoch
    from ..authoring_policy.service import parse_decision
    from ..qa.models import VisualQAReport
    from .candidate_review_models import AuthoringQualityCandidateDecisionV03

    if not isinstance(decision, AuthoringQualityCandidateDecisionV03):
        raise ValueError("exterior detail requires its typed candidate decision")

    def artifact_path(artifact):
        """Rehash a contained exact artifact before interpreting it."""
        path = contained(root, artifact.path)
        if sha256_file(path) != artifact.sha256:
            raise ValueError("exterior detail evidence changed")
        return path

    reservation = parse_decision(artifact_path(decision.epoch_reservation).read_bytes())
    if (
        reservation.schema_version != "0.6.0"
        or reservation.action != "revise_structure"
        or reservation.epoch_role != "structural_detail"
        or reservation.operation_id != decision.workflow_id
        or reservation.human_approval
    ):
        raise ValueError("exterior detail lacks exact V06 structural reservation")
    epoch = parse_detail_epoch(artifact_path(reservation.epoch).read_bytes())
    baseline = SceneSpec.model_validate_json(
        artifact_path(decision.baseline_scene_spec).read_bytes()
    )
    candidate = SceneSpec.model_validate_json(
        artifact_path(decision.candidate_scene_spec).read_bytes()
    )
    proof = prove_quality_scope(root, baseline, candidate, epoch)
    conditions = json.loads(artifact_path(decision.comparison_conditions).read_bytes())
    from ..qa.models import RenderPassManifest, VisualQARequest

    expected_conditions = dict(
        schema_version="0.1.0",
        material_plan_mode="scene_spec_only",
        material_readiness=False,
        subsequent_material_authoring_required=True,
        comparison="exterior_geometry_under_equal_scene_spec_materials",
    )
    for side in ("baseline", "candidate"):
        request = VisualQARequest.model_validate_json(
            artifact_path(getattr(decision, f"{side}_qa_request")).read_bytes()
        )
        if request.material_plan_mode != "scene_spec_only":
            raise ValueError("exterior comparison QA lacks explicit neutral material mode")
        manifest = RenderPassManifest.model_validate_json(
            artifact_path(getattr(decision, f"{side}_qa_manifest")).read_bytes()
        )
        expected_conditions[side] = dict(
            scene_sha256=getattr(decision, f"{side}_scene_spec").sha256,
            blend_sha256=getattr(decision, f"{side}_blend").sha256,
            build_fingerprint=manifest.build_fingerprint,
        )
    if conditions != expected_conditions:
        raise ValueError("exterior comparison does not bind equal neutral build conditions")
    if json.loads(artifact_path(decision.exterior_scope_proof).read_bytes()) != proof:
        raise ValueError("exterior detail scope proof differs")
    verify_quality_inventory(
        proof,
        artifact_path(decision.candidate_inventory),
        artifact_path(decision.candidate_validation),
    )
    before = VisualQAReport.model_validate_json(
        artifact_path(decision.baseline_qa_report).read_bytes()
    )
    after = VisualQAReport.model_validate_json(
        artifact_path(decision.candidate_qa_report).read_bytes()
    )
    delta = round(
        after.direct_metrics.overall_direct_score - before.direct_metrics.overall_direct_score, 6
    )
    silhouette = round(
        after.direct_metrics.silhouette_iou - before.direct_metrics.silhouette_iou, 6
    )
    if (
        abs(delta - decision.scores.direct_score_delta) > 1e-6
        or abs(silhouette - decision.scores.silhouette_delta) > 1e-6
    ):
        raise ValueError("exterior detail recorded scores differ from actual QA")
    from .candidate_review_service import _constraint_payload

    before_failed, _ = _constraint_payload(
        artifact_path(decision.baseline_constraints) if decision.baseline_constraints else None
    )
    after_failed, _ = _constraint_payload(
        artifact_path(decision.candidate_constraints) if decision.candidate_constraints else None
    )
    if decision.promotable and after_failed > before_failed:
        raise ValueError("exterior detail constraint failures increased")
    if decision.promotable and (delta < -1e-6 or silhouette < -1e-6):
        raise ValueError("exterior detail fixed-camera QA regressed")


def validate_quality_visual_review(root, decision, review):
    """Require paired-view improvement rather than inferring quality from numeric eligibility."""
    from .candidate_review_models import AuthoringQualityCandidateDecisionV03

    if not isinstance(decision, AuthoringQualityCandidateDecisionV03):
        raise ValueError("exterior detail visual gate needs its typed decision")
    if (
        review.comparison != "improved"
        or review.candidate_sha256 != decision.candidate_scene_spec.sha256
    ):
        raise ValueError("exterior detail visual comparison is not improved")
    if any(f.regression for f in review.findings) or not any(
        f.kind == "structural" and f.improved for f in review.findings
    ):
        raise ValueError("exterior detail lacks an actual improved structural finding")
    required = set()
    for artifact in (
        decision.baseline_authoring_diagnostics,
        decision.candidate_authoring_diagnostics,
    ):
        path = contained(root, artifact.path)
        if sha256_file(path) != artifact.sha256:
            raise ValueError("exterior detail paired diagnostic evidence changed")
        manifest = json.loads(path.read_bytes())
        required.update((item["path"], item["sha256"]) for item in manifest["images"])
    if any(
        f.comparison_conditions_sha256 != decision.comparison_conditions.sha256
        for f in review.findings
    ):
        raise ValueError("exterior finding is not bound to neutral comparison conditions")
    observed = {
        (item.path, item.sha256) for finding in review.findings for item in finding.evidence
    }
    if len(required) != 8 or not required.issubset(observed):
        raise ValueError("exterior detail findings must cover all eight actual paired views")


def comparison_conditions(root, baseline_spec, candidate_spec, baseline_blend, candidate_blend):
    """Bind both actual neutral builds without claiming finished material appearance."""
    from ..build_provenance import collect_build_provenance

    result = dict(
        schema_version="0.1.0",
        material_plan_mode="scene_spec_only",
        material_readiness=False,
        subsequent_material_authoring_required=True,
        comparison="exterior_geometry_under_equal_scene_spec_materials",
    )
    for side, spec, blend in (
        ("baseline", baseline_spec, baseline_blend),
        ("candidate", candidate_spec, candidate_blend),
    ):
        provenance = collect_build_provenance(
            root, root.name, scene_spec_path=spec, material_plan_mode="scene_spec_only"
        )
        result[side] = dict(
            scene_sha256=sha256_file(spec),
            blend_sha256=sha256_file(blend),
            build_fingerprint=provenance["fingerprint"],
        )
    return result


def quality_surface_blockers(root, epoch, candidate, inventory_path):
    """Validate the exact paired structural plan while explicitly deferring material readiness."""
    from ..analysis.models import ModelingPlan
    from ..analysis.surface_details import validate_surface_detail_contract

    path = contained(root, epoch.paired_modeling_plan.path)
    if sha256_file(path) != epoch.paired_modeling_plan.sha256:
        raise ValueError("quality paired modeling plan changed")
    model = ModelingPlan.model_validate_json(path.read_bytes())
    report = validate_surface_detail_contract(
        model, candidate, root, require_materials=False, inventory_path=inventory_path
    )
    return [item.message for item in report.checks if item.status == "failed"]
