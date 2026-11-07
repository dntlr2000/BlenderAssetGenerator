"""Read-only preflight for the existing current-material QA build boundary."""

import json
from pathlib import Path

from .service import AuthoringBoundaryError, contained


def current_material_readiness(root: Path) -> dict:
    """Route known semantic contract gaps to authoring without hiding integrity failures."""
    from ..materials.io import load_material_plan, load_shader_recipe
    from ..materials.validation import validate_material_contracts

    path = contained(root, "analysis/material_plan.json")
    if not path.exists():
        return {"status": "ready", "material_source": "scene_spec"}
    try:
        plan = load_material_plan(path)
        scene = json.loads(contained(root, "analysis/scene_spec.json").read_bytes())
        if plan.job_id != root.name or scene.get("job_id") != root.name:
            raise AuthoringBoundaryError("material contract job binding changed")
        contained(root, plan.scene_spec_path)
        manifests = set()
        for item in plan.materials:
            for value in (item.shader_recipe, item.texture_manifest):
                if value is not None:
                    dependency = contained(root, value)
                    if not dependency.is_file():
                        raise AuthoringBoundaryError("material dependency is missing")
            if item.texture_manifest:
                manifests.add(item.texture_manifest)
            if item.shader_recipe:
                recipe = load_shader_recipe(contained(root, item.shader_recipe))
                if recipe.texture_manifest:
                    manifests.add(recipe.texture_manifest)
        for relative in manifests:
            manifest = contained(root, relative)
            channels = json.loads(manifest.read_bytes()).get("channels", {})
            for channel in channels.values():
                if channel.get("path"):
                    channel_path = manifest.parent / channel["path"]
                    contained(root, channel_path.relative_to(root).as_posix())
        report = validate_material_contracts(plan, scene, root)
    except (OSError, ValueError) as exc:
        raise AuthoringBoundaryError("material contract integrity preflight failed") from exc
    failed = [item for item in report.checks if item.status == "failed"]
    if not failed and plan.stage == "authored":
        return {"status": "ready", "material_source": "current_contract"}
    # Only stable material-ID coverage is classified here. Missing/invalid graphs,
    # manifests, hashes or unknown failures retain the technical integrity boundary.
    if not all(
        item.id.startswith(("material_plan_coverage:", "scene_material:")) for item in failed
    ):
        raise AuthoringBoundaryError(
            "material preflight has an integrity or unknown contract failure"
        )
    return {
        "status": "material_authoring_required",
        "route": "local_material_revisions",
        "defect": "material_contract_coverage",
        "material_checks": [item.model_dump(mode="json") for item in failed],
        "material_stage": plan.stage,
        "strategy_switch": False,
        "native_execution_started": False,
        "next_intent": "material_initial",
    }


def material_boundary_status(root: Path, state) -> dict | None:
    """Expose semantic material correction only at the exact pending current-mode bridge."""
    if state.current_step_id != "qa.current_build":
        return None
    result = current_material_readiness(root)
    return result if result["status"] == "material_authoring_required" else None
