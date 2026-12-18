from __future__ import annotations

import hashlib
import json
import math
from pathlib import Path, PurePosixPath
from typing import Any, Literal

from .blender_artifacts import file_exists, native_io_path
from .blender_scripts.standard_custom_mesh_runtime import (
    validate_standard_custom_mesh_payload,
)
from .material_manifest import load_material_manifest
from .shader_recipe_runtime import load_runtime_shader_recipes

CAMERA_FINGERPRINT_FIELDS = (
    "projection",
    "location",
    "target",
    "focal_length_mm",
    "ortho_scale",
    "resolution",
)
BuildMaterialPlanMode = Literal["current", "scene_spec_only"]


class BuildProvenanceError(RuntimeError):
    """Report a missing, malformed, or stale canonical Blender-build fingerprint."""


def sha256_file(path: Path) -> str:
    """Stream exact source bytes through the same native path boundary used by Blender."""

    digest = hashlib.sha256()
    with open(native_io_path(path), "rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _read_text(path: Path) -> str:
    """Read UTF-8 provenance inputs without depending on host MAX_PATH support."""

    with open(native_io_path(path), encoding="utf-8") as handle:
        return handle.read()


def canonical_json_sha256(value: Any) -> str:
    """Hash one JSON-compatible value using the repository's canonical serialization."""

    encoded = json.dumps(
        value,
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=False,
    ).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()


def canonical_json_text(value: Any) -> str:
    """Serialize build provenance deterministically for storage in Blender properties."""

    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False)


def camera_contract_payload(camera: dict[str, Any]) -> dict[str, Any]:
    """Normalize SceneSpec camera scalar types exactly like the host Pydantic contract."""

    missing = sorted(set(CAMERA_FINGERPRINT_FIELDS) - set(camera))
    if missing:
        raise BuildProvenanceError(f"SceneSpec camera is missing fingerprint fields: {missing}")
    for field in ("location", "target"):
        value = camera[field]
        if not isinstance(value, (list, tuple)) or len(value) != 3:
            raise BuildProvenanceError(f"SceneSpec camera {field} must have three components")
    resolution = camera["resolution"]
    if not isinstance(resolution, (list, tuple)) or len(resolution) != 2:
        raise BuildProvenanceError("SceneSpec camera resolution must have two components")
    payload = {
        "focal_length_mm": float(camera["focal_length_mm"]),
        "location": [float(value) for value in camera["location"]],
        "ortho_scale": float(camera["ortho_scale"]),
        "projection": str(camera["projection"]),
        "resolution": [int(value) for value in resolution],
        "target": [float(value) for value in camera["target"]],
    }
    roll = float(camera.get("roll_deg", 0.0))
    if not math.isfinite(roll) or not -180.0 <= roll <= 180.0:
        raise BuildProvenanceError("Camera roll must be finite and within [-180, 180]")
    if roll != 0.0:
        payload["roll_deg"] = roll
    return payload


def camera_contract_fingerprint(camera: dict[str, Any]) -> str:
    """Hash the same fixed SceneSpec camera subset used by host-side visual QA."""

    return canonical_json_sha256(camera_contract_payload(camera))


def _relative_path(root: Path, path: Path, label: str) -> str:
    """Normalize a provenance path and reject sources outside the job workspace."""

    resolved = path.expanduser().resolve()
    try:
        return resolved.relative_to(root).as_posix()
    except ValueError as exc:
        raise BuildProvenanceError(f"{label} is outside the job workspace: {resolved}") from exc


def _texture_channel_hashes(
    root: Path,
    material_id: str,
    manifest_value: str | None,
) -> dict[str, dict[str, str]]:
    """Hash every image channel consumed by one validated texture manifest."""

    if not manifest_value:
        return {}
    manifest, _ = load_material_manifest(
        {"id": material_id, "texture_manifest": manifest_value},
        root,
    )
    if manifest is None:
        return {}
    result: dict[str, dict[str, str]] = {}
    for channel, contract in sorted(manifest["channels"].items()):
        resolved_value = contract.get("resolved_path")
        if not resolved_value:
            continue
        resolved = Path(str(resolved_value)).expanduser().resolve()
        result[str(channel)] = {
            "path": _relative_path(root, resolved, f"texture channel {channel}"),
            "sha256": sha256_file(resolved),
        }
    provenance = manifest.get("provenance")
    declared_hashes = provenance.get("generated_sha256", {}) if isinstance(provenance, dict) else {}
    if not isinstance(declared_hashes, dict):
        raise BuildProvenanceError(
            f"Texture manifest generated_sha256 must be an object for {material_id}"
        )
    for channel, declared in sorted(declared_hashes.items()):
        actual = result.get(str(channel), {}).get("sha256")
        if actual != declared:
            raise BuildProvenanceError(
                f"Texture channel hash does not match manifest provenance for "
                f"{material_id}.{channel}: expected={declared} actual={actual}"
            )
    return result


def _contained_relative_path(root: Path, raw_path: object, label: str) -> Path:
    """Resolve one normalized job-relative companion path without allowing escape."""

    if not isinstance(raw_path, str) or not raw_path or raw_path != raw_path.replace("\\", "/"):
        raise BuildProvenanceError(f"{label} path must be normalized job-relative text")
    parts = PurePosixPath(raw_path).parts
    unsafe_parts = any(part in {"", ".", ".."} for part in parts)
    if raw_path.startswith("/") or ":" in raw_path or unsafe_parts:
        raise BuildProvenanceError(f"{label} path is not contained")
    candidate = (root / Path(*parts)).resolve()
    try:
        candidate.relative_to(root.resolve())
    except ValueError as exc:
        raise BuildProvenanceError(f"{label} path escapes the job workspace") from exc
    return candidate


def _material_binding_override_paths(
    root: Path,
    scene_spec: dict[str, Any],
) -> dict[str, Path]:
    """Validate an optional exact material-slot derivative companion and return overrides."""

    manifest_path = root / "analysis" / "material_binding_derivative.json"
    if not file_exists(manifest_path):
        return {}
    try:
        payload = json.loads(_read_text(manifest_path))
    except (OSError, json.JSONDecodeError) as exc:
        raise BuildProvenanceError("material binding derivative companion is invalid") from exc
    if not isinstance(payload, dict) or payload.get("schema_version") != "0.1.0":
        raise BuildProvenanceError("material binding derivative companion version is invalid")
    if (
        payload.get("topology_unchanged") is not True
        or payload.get("canonical_geometry_payload_overwrite") is not False
    ):
        raise BuildProvenanceError("material binding derivative companion broadens geometry scope")
    receipt_path = _contained_relative_path(
        root,
        payload.get("source_receipt_path"),
        "material binding source receipt",
    )
    if not file_exists(receipt_path) or sha256_file(receipt_path) != payload.get(
        "source_receipt_sha256"
    ):
        raise BuildProvenanceError("material binding source receipt is stale")
    objects = {
        item.get("id"): item
        for item in scene_spec.get("objects", [])
        if isinstance(item, dict) and isinstance(item.get("id"), str)
    }
    bindings = payload.get("bindings")
    if not isinstance(bindings, list) or not bindings:
        raise BuildProvenanceError("material binding derivative companion has no bindings")
    overrides: dict[str, Path] = {}
    for binding in bindings:
        if not isinstance(binding, dict):
            raise BuildProvenanceError("material binding derivative entry is invalid")
        object_id = binding.get("object_id")
        scene_path = binding.get("scene_payload_path")
        item = objects.get(object_id)
        geometry = item.get("geometry") if isinstance(item, dict) else None
        if (
            not isinstance(geometry, dict)
            or geometry.get("kind") != "custom_mesh"
            or geometry.get("path") != scene_path
            or item.get("material_id") != binding.get("material_id")
        ):
            raise BuildProvenanceError("material binding entry differs from SceneSpec")
        source_path = _contained_relative_path(root, scene_path, "material binding source")
        derivative_path = _contained_relative_path(
            root,
            binding.get("derivative_path"),
            "material binding derivative",
        )
        if (
            not file_exists(source_path)
            or sha256_file(source_path) != binding.get("source_sha256")
            or not file_exists(derivative_path)
            or sha256_file(derivative_path) != binding.get("derivative_sha256")
        ):
            raise BuildProvenanceError("material binding payload hash is stale")
        if scene_path in overrides:
            raise BuildProvenanceError("material binding source paths are duplicated")
        overrides[str(scene_path)] = derivative_path
    return overrides


def _geometry_payload_hashes(root: Path, scene_spec: dict[str, Any]) -> dict[str, str]:
    """Validate Standard identity and hash every external geometry dependency."""

    payloads: dict[str, str] = {}
    material_binding_overrides = _material_binding_override_paths(root, scene_spec)
    objects = scene_spec.get("objects", [])
    if not isinstance(objects, list):
        raise BuildProvenanceError("SceneSpec objects must be an array")
    for item in objects:
        if not isinstance(item, dict):
            continue
        geometry = item.get("geometry")
        if not isinstance(geometry, dict):
            continue
        path_value = None
        if geometry.get("kind") == "custom_mesh":
            path_value = geometry.get("path")
        elif geometry.get("kind") == "terrain" and geometry.get("mode") == "heightmap":
            path_value = geometry.get("heightmap_path")
        if not path_value:
            continue
        if not isinstance(path_value, str):
            raise BuildProvenanceError(
                f"Geometry payload path for {item.get('id', '<unknown>')} must be a string"
            )
        source_resolved = (root / path_value).expanduser().resolve()
        relative = _relative_path(root, source_resolved, "geometry payload")
        resolved = material_binding_overrides.get(path_value, source_resolved)
        if not file_exists(resolved):
            raise BuildProvenanceError(f"Geometry payload does not exist: {resolved}")
        if geometry.get("kind") == "custom_mesh":
            try:
                raw_payload = json.loads(_read_text(resolved))
            except (OSError, json.JSONDecodeError) as exc:
                raise BuildProvenanceError(
                    f"Geometry payload is not valid JSON: {resolved}"
                ) from exc
            if (
                isinstance(raw_payload, dict)
                and raw_payload.get("payload_kind") == "standard_custom_mesh"
            ):
                try:
                    standard_payload = validate_standard_custom_mesh_payload(raw_payload)
                except RuntimeError as exc:
                    raise BuildProvenanceError(
                        f"Standard custom_mesh payload is invalid: {resolved}"
                    ) from exc
                if standard_payload["job_id"] != scene_spec.get("job_id") or standard_payload[
                    "object_id"
                ] != item.get("id"):
                    raise BuildProvenanceError(
                        "Standard custom_mesh identity differs from SceneSpec"
                    )
                for source_path_value, expected_sha256, label in (
                    (
                        standard_payload["source_scene_spec_path"],
                        standard_payload["source_scene_spec_sha256"],
                        "Standard source SceneSpec",
                    ),
                    (
                        standard_payload["source_blend_path"],
                        standard_payload["source_blend_sha256"],
                        "Standard source Blend",
                    ),
                ):
                    source_path = _contained_relative_path(
                        root,
                        source_path_value,
                        label,
                    )
                    if not file_exists(source_path) or sha256_file(source_path) != expected_sha256:
                        raise BuildProvenanceError(f"{label} hash is stale")
                source_scene_spec_path = _contained_relative_path(
                    root,
                    standard_payload["source_scene_spec_path"],
                    "Standard source SceneSpec",
                )
                try:
                    source_scene_spec = json.loads(_read_text(source_scene_spec_path))
                except (OSError, json.JSONDecodeError) as exc:
                    raise BuildProvenanceError("Standard source SceneSpec is invalid") from exc
                source_objects = source_scene_spec.get("objects")
                matches = (
                    [
                        source_item
                        for source_item in source_objects
                        if isinstance(source_item, dict)
                        and source_item.get("id") == standard_payload["object_id"]
                    ]
                    if isinstance(source_objects, list)
                    else []
                )
                source_geometry = matches[0].get("geometry") if len(matches) == 1 else None
                if (
                    source_scene_spec.get("job_id") != standard_payload["job_id"]
                    or not isinstance(source_geometry, dict)
                    or source_geometry.get("kind") != "custom_mesh"
                    or source_geometry.get("path") is not None
                    or source_geometry.get("vertices") != standard_payload["vertices"]
                    or source_geometry.get("faces") != standard_payload["faces"]
                ):
                    raise BuildProvenanceError(
                        "Standard payload topology differs from source SceneSpec"
                    )
        payloads[relative] = sha256_file(resolved)
    return dict(sorted(payloads.items()))


def _optional_interior_contract_hashes(root: Path) -> dict[str, Any] | None:
    """Bind an explicitly created interior scope and approval without changing legacy hashes."""

    scope_path = root / "architecture" / "interior_scope.json"
    if not file_exists(scope_path):
        return None
    approval_path = root / "architecture" / "interior_scope.approval.json"
    return {
        "scope_path": _relative_path(root, scope_path, "interior scope"),
        "scope_sha256": sha256_file(scope_path),
        "approval_path": (
            _relative_path(root, approval_path, "interior approval")
            if file_exists(approval_path)
            else None
        ),
        "approval_sha256": sha256_file(approval_path) if file_exists(approval_path) else None,
    }


def _optional_surface_detail_contract_hashes(root: Path) -> dict[str, Any] | None:
    """Bind validated detail IDs without importing host-only packages in Blender."""

    plan_path = root / "analysis" / "modeling_plan.json"
    if not file_exists(plan_path):
        return None
    try:
        raw = json.loads(_read_text(plan_path))
    except json.JSONDecodeError as exc:
        raise BuildProvenanceError(f"ModelingPlan is invalid JSON: {plan_path}") from exc
    details = raw.get("surface_details") if isinstance(raw, dict) else None
    if not details:
        return None
    if not isinstance(details, list):
        raise BuildProvenanceError(f"Surface-detail ModelingPlan contract is invalid: {plan_path}")
    # Host entry points perform the full Pydantic validation before Blender starts.
    # This lightweight pass keeps fingerprint collection usable in Blender's Python,
    # which intentionally does not inherit the host virtual environment.
    detail_ids: list[str] = []
    for detail in details:
        if not isinstance(detail, dict):
            raise BuildProvenanceError(
                f"Surface-detail ModelingPlan contract is invalid: {plan_path}"
            )
        detail_id = detail.get("id")
        if not isinstance(detail_id, str) or not detail_id.strip():
            raise BuildProvenanceError(
                f"Surface-detail ModelingPlan contract is invalid: {plan_path}"
            )
        detail_ids.append(detail_id)
    if len(detail_ids) != len(set(detail_ids)):
        raise BuildProvenanceError(f"Surface-detail ModelingPlan contract is invalid: {plan_path}")
    return {
        "modeling_plan_path": _relative_path(root, plan_path, "modeling plan"),
        "modeling_plan_sha256": sha256_file(plan_path),
        "surface_detail_ids": sorted(detail_ids),
    }


def _optional_assembly_contract_hashes(root: Path) -> dict[str, Any] | None:
    """Bind every spatial assembly frame while leaving legacy fingerprints unchanged."""

    plan_path = root / "analysis" / "modeling_plan.json"
    if not file_exists(plan_path):
        return None
    try:
        raw = json.loads(_read_text(plan_path))
    except json.JSONDecodeError as exc:
        raise BuildProvenanceError(f"ModelingPlan is invalid JSON: {plan_path}") from exc
    if not isinstance(raw, dict):
        raise BuildProvenanceError(f"Assembly ModelingPlan contract is invalid: {plan_path}")
    policy = raw.get("assembly_consistency_policy", "legacy_unbound")
    if policy == "legacy_unbound":
        return None
    if policy != "spatial_v1":
        raise BuildProvenanceError(f"Assembly ModelingPlan policy is invalid: {plan_path}")
    relationships = raw.get("assembly_relationships", [])
    if not isinstance(relationships, list):
        raise BuildProvenanceError(f"Assembly ModelingPlan contract is invalid: {plan_path}")
    relation_ids: list[str] = []
    for relationship in relationships:
        if not isinstance(relationship, dict):
            raise BuildProvenanceError(f"Assembly ModelingPlan contract is invalid: {plan_path}")
        relation_id = relationship.get("id")
        if not isinstance(relation_id, str) or not relation_id.strip():
            raise BuildProvenanceError(f"Assembly ModelingPlan contract is invalid: {plan_path}")
        relation_ids.append(relation_id)
    if len(relation_ids) != len(set(relation_ids)):
        raise BuildProvenanceError(
            f"Assembly ModelingPlan relationship IDs are duplicated: {plan_path}"
        )
    frame = raw.get("assembly_frame")
    if not isinstance(frame, dict) or not isinstance(frame.get("root_object_id"), str):
        raise BuildProvenanceError(f"Assembly ModelingPlan frame is invalid: {plan_path}")
    return {
        "modeling_plan_path": _relative_path(root, plan_path, "modeling plan"),
        "modeling_plan_sha256": sha256_file(plan_path),
        "policy": policy,
        "root_object_id": frame["root_object_id"],
        "relationship_ids": sorted(relation_ids),
    }


def collect_build_provenance(
    job_root: Path,
    job_id: str,
    *,
    scene_spec_path: Path | None = None,
    validate_contracts: bool = True,
    validate_surface_details: bool = True,
    surface_detail_inventory_path: Path | None = None,
    material_plan_mode: BuildMaterialPlanMode = "current",
) -> dict[str, Any]:
    """Collect exact build inputs under one explicit material-plan selection boundary."""

    from .paired_revision_runtime import assert_no_pending_pair

    assert_no_pending_pair(job_root)
    root = job_root.expanduser().resolve()
    if material_plan_mode not in {"current", "scene_spec_only"}:
        raise BuildProvenanceError(f"Unsupported build material-plan mode: {material_plan_mode!r}")
    spec_path = (
        scene_spec_path.expanduser().resolve()
        if scene_spec_path is not None
        else root / "analysis" / "scene_spec.json"
    )
    if not file_exists(spec_path):
        raise BuildProvenanceError(f"SceneSpec does not exist: {spec_path}")
    try:
        scene_spec = json.loads(_read_text(spec_path))
    except json.JSONDecodeError as exc:
        raise BuildProvenanceError(f"SceneSpec is invalid JSON: {spec_path}") from exc
    if not isinstance(scene_spec, dict) or scene_spec.get("job_id") != job_id:
        actual_job_id = scene_spec.get("job_id") if isinstance(scene_spec, dict) else None
        raise BuildProvenanceError(f"SceneSpec job_id {actual_job_id!r} does not match {job_id!r}")
    is_job_workspace = (
        file_exists(root / "job.json") or Path(native_io_path(root / "architecture")).is_dir()
    )
    reference_scope_payload: dict[str, Any] | None = None
    metadata_path = root / "job.json"
    reference_content_scope: str | None = None
    target_subject: str | None = None
    if file_exists(metadata_path):
        from .reference_scope import reference_content_scope_from_metadata

        try:
            metadata = json.loads(_read_text(metadata_path))
            reference_content_scope, target_subject = reference_content_scope_from_metadata(
                metadata
            )
        except (json.JSONDecodeError, ValueError) as exc:
            raise BuildProvenanceError(
                f"Reference content-scope metadata is invalid: {exc}"
            ) from exc
        if reference_content_scope != "full_reference":
            reference_scope_payload = {
                "reference_content_scope": reference_content_scope,
                "target_subject": target_subject,
            }
    if is_job_workspace and validate_contracts:
        from .analysis.assembly import validate_assembly_prebuild_contract
        from .analysis.models import ModelingPlan
        from .analysis.surface_details import validate_surface_detail_contract
        from .architecture.service import validate_scene_interior_scope
        from .materials.io import load_material_plan
        from .models import SceneSpec
        from .reference_scope import validate_scene_content_scope

        try:
            parsed_scene_spec = SceneSpec.model_validate(scene_spec)
        except ValueError as exc:
            raise BuildProvenanceError(f"SceneSpec contract is invalid: {spec_path}") from exc
        interior_report = validate_scene_interior_scope(
            parsed_scene_spec,
            root,
            write_report=False,
        )
        if not interior_report.ok:
            formatted = "; ".join(interior_report.errors)
            raise BuildProvenanceError(f"InteriorScope validation failed: {formatted}")
        if reference_content_scope is not None:
            try:
                validate_scene_content_scope(
                    parsed_scene_spec,
                    scope=reference_content_scope,
                    target_subject=target_subject,
                )
            except ValueError as exc:
                raise BuildProvenanceError(
                    f"Reference content-scope validation failed: {exc}"
                ) from exc
        modeling_plan_path = root / "analysis" / "modeling_plan.json"
        if file_exists(modeling_plan_path):
            try:
                modeling_plan = ModelingPlan.model_validate_json(_read_text(modeling_plan_path))
            except (OSError, ValueError) as exc:
                raise BuildProvenanceError(
                    f"ModelingPlan contract validation failed: {exc}"
                ) from exc
            assembly_report = validate_assembly_prebuild_contract(
                modeling_plan,
                parsed_scene_spec,
            )
            if not assembly_report.ok:
                formatted = "; ".join(
                    item.message for item in assembly_report.checks if item.status == "failed"
                )
                raise BuildProvenanceError(f"Assembly consistency validation failed: {formatted}")
            if validate_surface_details:
                try:
                    material_plan_path = root / "analysis" / "material_plan.json"
                    material_plan = (
                        load_material_plan(material_plan_path)
                        if material_plan_mode == "current" and file_exists(material_plan_path)
                        else None
                    )
                    surface_report = validate_surface_detail_contract(
                        modeling_plan,
                        parsed_scene_spec,
                        root,
                        material_plan=material_plan,
                        require_materials=material_plan is not None,
                        inventory_path=surface_detail_inventory_path,
                    )
                except (OSError, ValueError) as exc:
                    raise BuildProvenanceError(
                        f"Surface-detail contract validation failed: {exc}"
                    ) from exc
                if not surface_report.ok:
                    failures = "; ".join(
                        item.message for item in surface_report.checks if item.status == "failed"
                    )
                    raise BuildProvenanceError(
                        f"Surface-detail contract validation failed: {failures}"
                    )
    camera = scene_spec.get("camera")
    if not isinstance(camera, dict):
        raise BuildProvenanceError("SceneSpec camera must be an object")

    runtime_recipes = (
        load_runtime_shader_recipes(root, job_id) if material_plan_mode == "current" else {}
    )
    plan_path = root / "analysis" / "material_plan.json"
    selected_plan_path = (
        plan_path if material_plan_mode == "current" and file_exists(plan_path) else None
    )
    materials: dict[str, dict[str, Any]] = {}
    for material_id, runtime in sorted(runtime_recipes.items()):
        recipe_value = runtime.get("cbm_recipe_path")
        recipe_path = Path(str(recipe_value)).expanduser().resolve() if recipe_value else None
        manifest_value = runtime.get("cbm_texture_manifest")
        manifest_path_value = runtime.get("cbm_texture_manifest_path")
        manifest_path = (
            Path(str(manifest_path_value)).expanduser().resolve() if manifest_path_value else None
        )
        record: dict[str, Any] = {
            "shader_recipe_path": (
                _relative_path(root, recipe_path, "shader recipe") if recipe_path else None
            ),
            "shader_recipe_sha256": sha256_file(recipe_path) if recipe_path else None,
            "texture_manifest_path": (
                _relative_path(root, manifest_path, "texture manifest") if manifest_path else None
            ),
            "texture_manifest_sha256": (sha256_file(manifest_path) if manifest_path else None),
            "texture_channels": _texture_channel_hashes(
                root,
                material_id,
                str(manifest_value) if manifest_value else None,
            ),
        }
        record["fingerprint"] = canonical_json_sha256(record)
        materials[material_id] = record

    payload: dict[str, Any] = {
        "schema_version": "0.5.0",
        "job_id": job_id,
        "scene_spec_path": _relative_path(root, spec_path, "SceneSpec"),
        "scene_spec_sha256": sha256_file(spec_path),
        "geometry_payloads_sha256": _geometry_payload_hashes(root, scene_spec),
        "camera_fingerprint": camera_contract_fingerprint(camera),
        "material_plan_path": (
            _relative_path(root, selected_plan_path, "material plan")
            if selected_plan_path is not None
            else None
        ),
        "material_plan_sha256": (
            sha256_file(selected_plan_path) if selected_plan_path is not None else None
        ),
        "materials": materials,
    }
    if material_plan_mode != "current":
        payload["material_plan_mode"] = material_plan_mode
    interior_contracts = _optional_interior_contract_hashes(root)
    if interior_contracts is not None:
        payload["interior_contracts"] = interior_contracts
    if reference_scope_payload is not None:
        payload["reference_content_scope"] = reference_scope_payload
    surface_detail_contracts = _optional_surface_detail_contract_hashes(root)
    if surface_detail_contracts is not None:
        payload["surface_detail_contracts"] = surface_detail_contracts
    assembly_contracts = _optional_assembly_contract_hashes(root)
    if assembly_contracts is not None:
        payload["assembly_contracts"] = assembly_contracts
    from .attachment_runtime import REGISTRATION_PATH, selected_attachment

    attachment = selected_attachment(root, job_id, spec_path)
    if attachment is not None:
        payload["attachment_intent"] = attachment
        payload["attachment_registration_sha256"] = sha256_file(root / REGISTRATION_PATH)
        metadata = json.loads((root / "job.json").read_bytes())
        if "attachment_revision" in metadata:
            payload["attachment_revision"] = metadata["attachment_revision"]
        if material_plan_mode == "scene_spec_only":
            from .authored_material_runtime import provenance_closure

            closure = provenance_closure(root, metadata)
            if closure is not None:
                payload["authored_material_identity_split_closure"] = closure
    payload["fingerprint"] = canonical_json_sha256(payload)
    return payload


def require_matching_build_provenance(
    stored_json: str,
    expected_fingerprint: str,
    *,
    operation: str = "baking",
) -> dict[str, Any]:
    """Reject a Blender scene whose embedded build inputs differ from current contracts."""

    try:
        stored = json.loads(stored_json)
    except (TypeError, json.JSONDecodeError) as exc:
        raise BuildProvenanceError("Blender scene build provenance is missing or invalid") from exc
    if not isinstance(stored, dict):
        raise BuildProvenanceError("Blender scene build provenance must be an object")
    declared = stored.get("fingerprint")
    unsigned = dict(stored)
    unsigned.pop("fingerprint", None)
    actual = canonical_json_sha256(unsigned)
    if declared != actual:
        raise BuildProvenanceError(
            f"Blender scene build provenance is internally inconsistent: {declared} != {actual}"
        )
    if actual != expected_fingerprint:
        raise BuildProvenanceError(
            "Blender scene is stale relative to SceneSpec/material contracts; "
            f"rebuild before {operation} ({actual} != {expected_fingerprint})"
        )
    return stored
