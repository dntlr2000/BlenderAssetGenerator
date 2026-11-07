"""Explicit finite continuation of the three quad jobs using shared host validation functions."""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import time
from pathlib import Path

from quad_reference_recipes import REFERENCE_HASHES
from quad_revalidation_ledger import Ledger, digest
from quad_revalidation_recipes import make_revalidation_recipe
from validate_quad_references import execute, write_once

from codex_blender_modeler.comparison_lighting import (
    CAMERA_STUDIO_PROFILE,
    lighting_implementation_sha256,
)
from codex_blender_modeler.config import get_settings
from codex_blender_modeler.models import SceneSpec
from codex_blender_modeler.production.validation import ensure_contained_production_path
from codex_blender_modeler.qa.reference_mask import validate_explicit_reference_seeds
from codex_blender_modeler.qa.service import run_scene_spec_visual_qa_snapshot
from codex_blender_modeler.reference_fidelity.models import (
    ModelingHypothesisV01,
    VisualFindingSetV01,
)
from codex_blender_modeler.reference_fidelity.service import (
    artifact_at,
    capture_render_evidence,
    publish,
    read_artifact,
)
from codex_blender_modeler.reference_fidelity.validation_decision import (
    ReferenceValidationDecisionV01,
    ReferenceValidationRequestV01,
    derive_validation_decision,
    publish_validation_decision,
    require_validated_selection,
)
from codex_blender_modeler.structural_geometry.models import StructuralGeometryCandidate
from codex_blender_modeler.structural_geometry.service import materialize_structural_candidate


def context(plan_path, item_id):
    """Rehash the fixed source and select a declared item in its original owning external job."""
    plan_path = plan_path.resolve()
    plan_path.relative_to(Path("E:/CodexValidation").resolve())
    plan = json.loads(plan_path.read_bytes())
    if (
        plan.get("contract_kind") != "quad_visual_revalidation_run"
        or plan.get("schema_version") != "0.1.0"
    ):
        raise ValueError("unknown revalidation plan")
    repository = Path(__file__).resolve().parents[1]
    for path, expected in plan["source_files"].items():
        if (
            digest(ensure_contained_production_path(repository, repository / path, must_exist=True))
            != expected
        ):
            raise ValueError(f"fixed execution source changed: {path}")
    workspace = Path(plan["workspace"]).resolve()
    workspace.relative_to(Path("E:/CodexValidation").resolve())
    os.environ["CBM_WORKSPACE_ROOT"] = str(workspace)
    item = plan["items"][item_id]
    asset = item["asset"]
    root = ensure_contained_production_path(
        workspace, workspace / plan["jobs"][asset], must_exist=True
    )
    if digest(root / "input/reference.png") != REFERENCE_HASHES[asset]:
        raise ValueError("immutable reference changed")
    if plan["consumed_before"]["per_asset_candidates"] != {"cloth": 2, "rock": 3, "wood": 3}:
        raise ValueError("historical candidate consumption changed")
    directory = ensure_contained_production_path(
        root, root / "fidelity" / plan["run_id"] / "items" / item_id, must_exist=False
    )
    directory.mkdir(parents=True, exist_ok=True)
    book = Ledger(plan_path.parent / "ledger", plan_path)
    return plan, item, root, directory, book


def observed_scene(root, plan, spec):
    """Bind frozen whole-part observations and validate mask seeds before any native effect."""
    hypothesis = ModelingHypothesisV01.model_validate_json(
        (root / "fidelity" / plan["run_id"] / "hypothesis.json").read_bytes()
    )
    if len(spec["objects"]) != 1 or not hypothesis.observations:
        raise ValueError("quad validation requires one observed whole-part object")
    sources = [
        source
        for source in spec["sources"]
        if source["kind"] == "reference" and source["path"] == hypothesis.reference.path
    ]
    if len(sources) != 1:
        raise ValueError("frozen reference must identify exactly one source")
    spec["objects"][0]["evidence"] = [
        {
            "source_id": sources[0]["id"],
            "bbox_norm": list(hypothesis.observations[0].region),
            "status": "observed",
            "confidence": 0.85,
        }
    ]
    scene = SceneSpec.model_validate_json(json.dumps(spec))
    validate_explicit_reference_seeds(
        root, root / "input/reference.png", scene, hypothesis.reference_mask_seed_evidence
    )
    return scene


def revision_evidence(root, plan, item, decision_path):
    """Require the exact preceding candidate's unresolved decision before charging a revision."""
    ordinal = item.get("ordinal")
    if ordinal not in (4, 5):
        raise ValueError("only the declared initial and one revision candidate are permitted")
    if ordinal == 4:
        if decision_path is not None:
            raise ValueError("initial candidate does not consume a revision decision")
        return None
    if decision_path is None:
        raise ValueError("revision requires source-bound preceding visual/technical findings")
    artifact = artifact_at(root, decision_path)
    recorded = ReferenceValidationDecisionV01.model_validate_json(read_artifact(root, artifact))
    actual = derive_validation_decision(root, recorded.request)
    request = ReferenceValidationRequestV01.model_validate_json(read_artifact(root, actual.request))
    preceding = root / "fidelity" / plan["run_id"] / "items" / f"{item['asset']}-v004"
    (root / request.candidate_scene.path).resolve().relative_to(preceding.resolve())
    if recorded != actual or actual.selection_status != "blocked":
        raise ValueError("revision decision is stale or has no unresolved blocker")
    if actual.visual_status == "unscorable":
        raise ValueError("resolve missing review evidence before another revision")
    return artifact.model_dump(mode="json")


def prepare(plan, item, root, directory, book, item_id, parameters, revision_decision=None):
    """Prepare one charged new candidate or an unchanged-geometry comparison control."""
    asset = item["asset"]
    baseline = ensure_contained_production_path(root, root / item["source_scene"], must_exist=True)
    if digest(baseline) != item["source_scene_sha256"]:
        raise ValueError("preserved comparison source changed")
    if item["kind"] == "reuse":
        write_once(
            directory / "reuse.json",
            {"scene": item["source_scene"], "scene_sha256": digest(baseline)},
        )
        return
    inputs = {
        "baseline": digest(baseline),
        "parameters": parameters,
        "camera": plan["cameras"][asset],
    }
    spec = json.loads(baseline.read_bytes())
    spec["camera"] = plan["cameras"][asset]
    observed = observed_scene(root, plan, spec)
    if item["kind"] == "candidate":
        inputs["revision_decision"] = revision_evidence(root, plan, item, revision_decision)

    def author():
        """Persist the exact candidate inputs and materialize only its whitelisted data recipe."""
        write_once(directory / "authoring_inputs.json", inputs)
        spec = observed.model_dump(mode="json")
        if item["kind"] == "candidate":
            geometry, exceptions = make_revalidation_recipe(asset, parameters)
            candidate = StructuralGeometryCandidate.model_validate_json(
                json.dumps(
                    {
                        "semantic_id": f"asset.{asset}",
                        "geometry": geometry,
                        "geometry_intent": {
                            "topology_policy": "static_prop_closed",
                            "smoothing_policy": {"mode": "flat"},
                        },
                    }
                )
            )
            write_once(directory / "triangle_exceptions.json", {"exceptions": exceptions})
            relative = directory.relative_to(root).as_posix()

            def materialize():
                """Execute the fixed structural host and retain exact MeshPayload hashes."""
                materialize_structural_candidate(
                    job_root=root,
                    candidate=candidate,
                    candidate_relative_path=f"{relative}/recipe.json",
                    mesh_relative_path=f"{relative}/mesh.json",
                    blend_relative_path=f"{relative}/materialized.blend",
                    report_relative_path=f"{relative}/materialize.json",
                    mesh_payload_version="0.2.0",
                    material_id=f"mat.{asset}",
                )
                return {"mesh_sha256": digest(directory / "mesh.json")}

            book.run(f"{item_id}-materialize", "materialize", inputs, materialize)
            spec["objects"][0]["geometry"] = {
                "kind": "custom_mesh",
                "path": f"{relative}/mesh.json",
            }
            spec["objects"][0]["shade_smooth"] = False
            spec["nominal_scene_size"] = [
                max(v[k] for v in geometry["vertices"]) - min(v[k] for v in geometry["vertices"])
                for k in range(3)
            ]
        scene = SceneSpec.model_validate_json(json.dumps(spec))
        write_once(directory / "scene_spec.json", scene.model_dump(mode="json"))
        return {"scene_spec_sha256": digest(directory / "scene_spec.json")}

    if item["kind"] == "candidate":
        book.run(f"{item_id}-candidate", f"candidate.{asset}", inputs, author)
    else:
        author()


def native(asset, blend, output, stage, *, glb=None):
    """Invoke only the fixed native diagnostic/import script with exact source hashes."""
    script = Path(__file__).with_name("validate_quad_references_native.py")
    command = [
        get_settings().blender_bin,
        "--background",
        str(blend),
        "--disable-autoexec",
        "--python-exit-code",
        "1",
        "--python",
        str(script),
        "--",
        "--asset",
        asset,
        "--stage",
        stage,
        "--output",
        str(output),
        "--blend",
        str(blend),
        "--blend-sha256",
        digest(blend),
        "--detailed",
    ]
    if glb is not None:
        command += ["--glb", str(glb)]
    start = time.monotonic()
    result = subprocess.run(
        command,
        stdin=subprocess.DEVNULL,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=900,
    )
    write_once(
        output.parent / f"{output.name}_command.json",
        {
            "command": command,
            "exit_code": result.returncode,
            "seconds": time.monotonic() - start,
            "stdout": result.stdout,
            "stderr": result.stderr,
        },
    )
    if result.returncode:
        raise RuntimeError(f"native {stage} failed; exact evidence retained")
    return {"report_sha256": digest(output / "report.json")}


def capture(root, directory, scene, qa_dir):
    """Bind actual seven-pass QA and four diagnostic images without changing either artifact."""
    run_id = json.loads((qa_dir / "render_pass_manifest.json").read_bytes())["run_id"]
    evidence = capture_render_evidence(
        root,
        qa_run_id=run_id,
        qa_run_dir=qa_dir,
        scene_spec_path=scene,
        output_dir=directory / "capture",
    )
    auxiliary = [
        artifact_at(root, path) for path in sorted((directory / "diagnostics").glob("*.png"))
    ]
    evidence = evidence.model_copy(update={"auxiliary_views": auxiliary})
    publish(root, directory / "render_evidence.json", evidence)
    return {"render_evidence_sha256": digest(directory / "render_evidence.json")}


def validate_run_request(plan, item, root, scene, request_path):
    """Reject weakened frozen observations and omitted or replaced comparison anchors."""
    request = ReferenceValidationRequestV01.model_validate_json(request_path.read_bytes())
    if request.candidate_scene != artifact_at(root, scene):
        raise ValueError("validation request names another staged scene")
    if request.comparison_required != (item["asset"] != "cloth"):
        raise ValueError("validation request changes the frozen comparison requirement")
    expected = artifact_at(root, root / "fidelity" / plan["run_id"] / "hypothesis.json")
    controls = {
        key
        for key, value in plan["items"].items()
        if value["asset"] == item["asset"] and value["kind"] == "control"
    }
    if len(request.baselines) != len(controls):
        raise ValueError("validation request omits or adds a frozen anchor")
    seen = set()
    for index, pair in enumerate([request.reviews, *request.baselines]):
        loaded = [
            VisualFindingSetV01.model_validate_json(read_artifact(root, s.review))
            for s in (pair.author, pair.independent)
        ]
        if any(review.hypothesis != expected for review in loaded):
            raise ValueError("validation request changes the frozen observations")
        if loaded[0].evidence != loaded[1].evidence:
            raise ValueError("two reviewers inspected different anchor sources")
        if index:
            prefix = root / "fidelity" / plan["run_id"] / "items"
            relative = (root / loaded[0].evidence.scene_spec.path).relative_to(prefix)
            anchor = relative.parts[0]
            if anchor not in controls or anchor in seen:
                raise ValueError("validation request repeats or replaces a frozen anchor")
            seen.add(anchor)
    return request


def main():
    """Run one finite stage without canonical promotion, automatic loops or approval inference."""
    parser = argparse.ArgumentParser()
    parser.add_argument("--revalidation-plan", type=Path, required=True)
    parser.add_argument("--item", required=True)
    parser.add_argument(
        "--stage",
        required=True,
        choices=(
            "prepare",
            "build",
            "inventory",
            "diagnostics",
            "qa",
            "capture",
            "evaluate",
            "export",
            "import",
            "finalize",
        ),
    )
    parser.add_argument("--parameters", type=Path)
    parser.add_argument("--revision-decision", type=Path)
    parser.add_argument(
        "--export-purpose", choices=("diagnostic", "validated"), default="diagnostic"
    )
    parser.add_argument("--export-attempt", type=int, choices=(1, 2), default=1)
    args = parser.parse_args()
    plan, item, root, directory, book = context(args.revalidation_plan, args.item)
    asset = item["asset"]
    reused = item["kind"] == "reuse"
    scene = root / item["source_scene"] if reused else directory / "scene_spec.json"
    blend = root / item["source_blend"] if reused else directory / "author.blend"
    qa_dir = root / item["source_qa"] if reused else directory / "qa"
    if args.stage == "prepare":
        parameters = json.loads(args.parameters.read_bytes()) if args.parameters else {}
        prepare(plan, item, root, directory, book, args.item, parameters, args.revision_decision)
        return
    inputs = {"scene_sha256": digest(scene)}
    if blend.exists():
        inputs["blend_sha256"] = digest(blend)
    operation = f"{args.item}-{args.stage}"
    if args.stage == "build":
        if reused:
            raise ValueError("reused Cloth must not be rebuilt")

        def build():
            """Build one staged SceneSpec through the unchanged whitelisted Blender runner."""
            execute(
                directory,
                "build_command",
                "build_scene.py",
                ["--job-root", str(root), "--spec", str(scene), "--output", str(blend)],
            )
            return {"blend_sha256": digest(blend)}

        book.run(operation, "build", {"scene_sha256": digest(scene)}, build)
    elif args.stage == "inventory":

        def inspect():
            """Inspect the actual saved authoring file without changing canonical sources."""
            execute(
                directory,
                "inspect_command",
                "inspect_scene.py",
                ["--output", str(directory / "inventory.json")],
                blend,
            )
            return {"inventory_sha256": digest(directory / "inventory.json")}

        book.run(operation, "inventory", inputs, inspect)
    elif args.stage == "diagnostics":
        book.run(
            operation,
            "diagnostics",
            inputs,
            lambda: native(asset, blend, directory / "diagnostics", "diagnostics"),
        )
    elif args.stage == "qa":
        if reused:
            raise ValueError("use capture to reuse Cloth's original actual QA")
        hypothesis = ModelingHypothesisV01.model_validate_json(
            (root / "fidelity" / plan["run_id"] / "hypothesis.json").read_bytes()
        )

        def render():
            """Render exactly seven passes using the frozen reference-only mask and camera rig."""
            result = run_scene_spec_visual_qa_snapshot(
                root.name,
                scene_spec_path=scene,
                blend_path=blend,
                run_dir=qa_dir,
                run_id=f"{plan['run_id']}-{args.item}",
                record_fidelity_conditions=True,
                reference_mask_seed_evidence=hypothesis.reference_mask_seed_evidence,
                comparison_lighting_profile=CAMERA_STUDIO_PROFILE,
                lighting_implementation_sha256=lighting_implementation_sha256(),
            )
            write_once(directory / "qa_execution.json", result)
            return {"qa_report_sha256": digest(qa_dir / "visual_qa_report.json")}

        book.run(operation, "qa", inputs, render)
    elif args.stage == "capture":
        capture(root, directory, scene, qa_dir)
    elif args.stage == "evaluate":
        validate_run_request(plan, item, root, scene, directory / "request.json")
        publish_validation_decision(root, directory / "request.json", directory / "decision.json")
    elif args.stage in {"export", "import"}:
        if asset == "cloth" or item["kind"] != "candidate":
            raise ValueError("only newly selected Wood/Rock candidates may export/import")
        output = directory / f"export_{args.export_attempt:02d}"
        glb = output / f"{asset}.glb"
        operation += f"-{args.export_attempt:02d}"
        if args.stage == "export":
            if args.export_purpose == "validated":
                validate_run_request(plan, item, root, scene, directory / "request.json")
                require_validated_selection(
                    root, artifact_at(root, directory / "decision.json"), artifact_at(root, scene)
                )

            def export():
                """Retain an explicit diagnostic or validated derivative, never a package."""
                output.mkdir(exist_ok=False)
                write_once(
                    output / "source.json",
                    {**inputs, "purpose": args.export_purpose, "production_package": False},
                )
                execute(
                    output,
                    "export_command",
                    "export_scene.py",
                    ["--format", "glb", "--output", str(glb)],
                    blend,
                )
                return {"glb_sha256": digest(glb)}

            book.run(operation, f"export.{asset}", inputs, export)
        else:
            book.run(
                operation,
                f"import.{asset}",
                {**inputs, "glb_sha256": digest(glb)},
                lambda: native(asset, blend, output / "clean_import", "roundtrip", glb=glb),
            )
    else:
        validate_run_request(plan, item, root, scene, directory / "final_request.json")
        decision = publish_validation_decision(
            root, directory / "final_request.json", directory / "final_decision.json"
        )
        require_validated_selection(root, decision, artifact_at(root, scene), final=True)
        write_once(
            directory / "selected_result.json",
            {"decision": decision.model_dump(mode="json"), "human_acceptance": "not_recorded"},
        )
    print(json.dumps({"item": args.item, "stage": args.stage, "status": "executed"}))


if __name__ == "__main__":
    main()
