"""Synthetic native stage outputs verify reuse boundaries, never actual Blender asset quality."""

# ruff: noqa: F811
import copy
import json
from pathlib import Path
from types import SimpleNamespace as NS

import pytest
from test_pre_native_recovery import pair, prefix  # noqa: F401

from codex_blender_modeler.authoring_policy import service
from codex_blender_modeler.auto_revision import native_stage_recovery as recovery
from codex_blender_modeler.auto_revision.quality_candidate import prove_quality_scope
from codex_blender_modeler.models import SceneSpec
from codex_blender_modeler.revision import preview_revision_plan
from codex_blender_modeler.workspace import sha256_file


@pytest.fixture
def stage(prefix, monkeypatch):
    """Create strictly hash-bound synthetic artifacts matching the six-call completed prefix."""
    from codex_blender_modeler.authoring_policy import detail_epoch

    p = prefix
    state = json.loads(p.state_path.read_bytes())
    state["steps"][1]["attempt_count"] = 2
    p.state_path.write_text(json.dumps(state))
    failure = p.attempt.model_copy(
        update=dict(
            attempt_id="attempt-0002-synthetic",
            error_type="ValueError",
            error_message="exterior detail native topology is missing or degenerate",
        )
    )
    p.write(f"workflows/{p.wf}/attempts/revision.evaluate/{failure.attempt_id}.json", failure)
    before = SceneSpec.model_validate_json((p.trial / "baseline/scene_spec.json").read_bytes())
    after = SceneSpec.model_validate_json((p.trial / "candidate/scene_spec.json").read_bytes())
    model = NS(
        schema_version="0.5.0",
        epoch_id="synthetic",
        scope=NS(
            structural_targets=[before.objects[0].id],
            added_object_ids=[],
            material_targets=[before.objects[0].material_id],
            visible_features=["plates"],
        ),
    )
    e = p.write("epoch.json", {"synthetic": True})
    p.policy.epoch = service.artifact(p.root, e)
    monkeypatch.setattr(detail_epoch, "parse_detail_epoch", lambda _: model)
    scope = prove_quality_scope(p.root, before, after, model)
    identifier, expected = next(iter(scope["objects"].items()))
    inventory = dict(
        job_id=p.root.name,
        blender_version="5.0.1",
        objects=[
            dict(
                cbm_id=identifier,
                type="MESH",
                vertices=expected["vertices"],
                polygons=expected["polygons"],
                active_uv="UVMap",
                uv_layers=[expected["uv_metrics"]],
            )
        ],
    )
    for side in ("baseline", "candidate"):
        directory = p.trial / side / "build"
        directory.mkdir()
        (directory / "scene.blend").write_bytes(f"synthetic-{side}".encode())
        (directory / "scene_inventory.json").write_text(json.dumps(inventory))
        (directory / "validation.json").write_text('{"ok":true,"errors":[]}')
    _, diff = preview_revision_plan(
        scene_spec_path=p.trial / "baseline/scene_spec.json", plan_path=p.rev
    )
    diff["result_spec_sha256"] = sha256_file(p.trial / "candidate/scene_spec.json")
    (p.trial / "revision_diff.json").write_text(json.dumps(diff))
    return NS(p=p, model=model, failure=failure, inventory=inventory, scope=scope)


def proof(s, **kwargs):
    """Exercise the production stage proof against exact synthetic bytes."""
    return recovery.validate_native_stage_checkpoint(s.p.root, s.p.wf, s.p.trialid, **kwargs)


def test_stage_proof_preserves_six_outputs_and_archive_semantics(stage):
    """No live-state substitution is needed to validate an immutable archived checkpoint."""
    s = stage
    recorded = proof(s)
    assert (
        recorded["completed_native_calls"] == 6 and recorded["additional_topology_inspections"] == 1
    )
    saved = {
        v["sha256"]: (s.p.root / v["path"]).read_bytes()
        for v in recorded.values()
        if isinstance(v, dict)
    }
    archive = s.p.root / "flat_archive"
    archive.mkdir()
    for digest, data in saved.items():
        (archive / f"{digest}.blob").write_bytes(data)
    (s.p.trial / "candidate/qa").mkdir()
    recovery.validate_recorded_native_stage_checkpoint(
        s.p.root,
        recorded,
        workflow_id=s.p.wf,
        trial_id=s.p.trialid,
        artifact_resolver=lambda item: archive / f"{item['sha256']}.blob",
    )
    with pytest.raises(ValueError, match="later-stage"):
        proof(s)


@pytest.mark.parametrize(
    "tamper", ["native_extra", "inventory", "validation", "second_error", "diff", "closed"]
)
def test_stage_rejects_ambiguous_or_changed_evidence(stage, tamper):
    """Only the known missing-field condition can consume the explicit one-call inspection."""
    p = stage.p
    if tamper == "native_extra":
        (p.trial / "candidate/other.blend").write_bytes(b"unknown")
    elif tamper == "inventory":
        path = p.trial / "candidate/build/scene_inventory.json"
        data = json.loads(path.read_bytes())
        data["objects"][0]["vertices"] += 1
        path.write_text(json.dumps(data))
    elif tamper == "validation":
        (p.trial / "candidate/build/validation.json").write_text('{"ok":false}')
    elif tamper == "second_error":
        changed = stage.failure.model_copy(update={"error_message": "native Blender crashed"})
        p.write(f"workflows/{p.wf}/attempts/revision.evaluate/{changed.attempt_id}.json", changed)
    elif tamper == "diff":
        (p.trial / "revision_diff.json").write_text("{}")
    else:
        p.write("authoring_policy/results/0030.json", {})
    with pytest.raises(ValueError):
        proof(stage)


@pytest.mark.parametrize("drive_evaluator", [False, True])
def test_one_reinspection_no_rebuild_and_no_reuse(stage, monkeypatch, drive_evaluator):
    """Real checkpoint/permit/UV gates surround one explicitly mocked native inspection call."""
    from codex_blender_modeler import blender_runner
    from codex_blender_modeler.authoring_policy import detail_epoch_native_checkpoint as core
    from codex_blender_modeler.authoring_policy import detail_epoch_runtime as runtime

    s = stage
    p = s.p
    repair = NS(trial_id=p.trialid)
    current = NS(validated=True, model=s.model, role="structural_detail", workflow_id=p.wf)
    monkeypatch.setattr(runtime, "active_context", lambda _: current)
    monkeypatch.setattr(core, "validated_native_stage_repair", lambda *a: repair)
    p.write(core.native_stage_path(s.model), {"synthetic": True})
    reservations = []
    closed = []
    calls = []

    def reserve(*args):
        """Simulate the separate paid decision without claiming genuine authority validation."""
        reservations.append(args)
        p.write("authoring_policy/decisions/0031.json", {"synthetic": True})
        return NS(sequence=31)

    monkeypatch.setattr(core, "reserve_topology_reinspection", reserve)
    monkeypatch.setattr(service, "close", lambda *a, **k: closed.append(k))
    protected = {f: sha256_file(f) for f in p.trial.rglob("*") if f.is_file()}
    assert recovery.prepare_native_stage_retry(
        p.root, p.root / f"workflows/{p.wf}", p.step, "b" * 64
    )
    running = s.failure.model_copy(
        update=dict(
            attempt_id="attempt-0003-synthetic",
            status="running",
            error_type=None,
            error_message=None,
            reason_code=None,
            completed_at=None,
        )
    )
    p.write(f"workflows/{p.wf}/attempts/revision.evaluate/{running.attempt_id}.json", running)

    def inspect(script, args, *, blend_file):
        """Emit synthetic topology diagnostics from an unchanged saved fixture blend."""
        calls.append((script, args, blend_file))
        assert script == "inspect_scene.py" and args[-1] == "--include-topology"
        inventory = copy.deepcopy(s.inventory)
        for obj in inventory["objects"]:
            obj["polygon_topology"] = dict(
                authored=dict(degenerate_faces=0), evaluated=dict(degenerate_faces=0)
            )
        inventory["topology_inspection"] = dict(
            schema_version="0.1.0",
            scope="all_generated_meshes_authored_and_evaluated",
            source_blend_sha256=sha256_file(blend_file),
            inspector_sha256=sha256_file(
                Path(recovery.__file__).parents[1] / "blender_scripts/inspect_scene.py"
            ),
            scene_modified_or_saved=False,
        )
        Path(args[1]).write_text(json.dumps(inventory))
        return NS(returncode=0)

    monkeypatch.setattr(blender_runner, "run_blender", inspect)
    if drive_evaluator:
        _evaluate_from_checkpoint(s, monkeypatch)
        result = {"candidate_inventory": p.trial / "candidate/build/topology_inventory.json"}
    else:
        result = recovery.resume_native_stage(p.root, p.wf, p.trialid, "b" * 64)
    assert len(calls) == len(reservations) == 1 and closed[0]["outcome"] == "succeeded"
    assert result["candidate_inventory"].name == "topology_inventory.json"
    assert protected == {f: sha256_file(f) for f in protected}
    with pytest.raises(ValueError):
        recovery.resume_native_stage(p.root, p.wf, p.trialid, "b" * 64)
    assert len(calls) == len(reservations) == 1


def test_inspector_selects_unflagged_meshes_without_mutating_semantics():
    """Execute the actual inspector selector without importing Blender or fabricating mesh flags."""
    import ast

    script = Path(recovery.__file__).parents[1] / "blender_scripts/inspect_scene.py"
    source = ast.parse(script.read_text(encoding="utf-8"))
    function = next(
        n for n in source.body if isinstance(n, ast.FunctionDef) and n.name == "_requires_topology"
    )
    namespace = {}
    exec(compile(ast.Module(body=[function], type_ignores=[]), str(script), "exec"), namespace)
    selector = namespace["_requires_topology"]
    obj = {"cbm_id": "fixture"}
    assert selector(obj, True) and not selector(obj, False)
    assert obj == {"cbm_id": "fixture"}
    assert not selector({}, True)
    assert selector({"cbm_preserve_polygon_tessellation": True}, False)


def _evaluate_from_checkpoint(stage, monkeypatch):
    """Run actual evaluator/decision validation; only authority and rendering IO are synthetic."""
    import test_candidate_review as fixtures
    from PIL import Image
    from test_authoring_promotion import _native_diagnostics

    from codex_blender_modeler.authoring_policy import diagnostics, quality_paired, workflow
    from codex_blender_modeler.auto_revision import candidate_review_service as api
    from codex_blender_modeler.auto_revision import quality_candidate
    from codex_blender_modeler.qa.hashing import canonical_model_sha256
    from codex_blender_modeler.qa.models import RenderPassManifest, VisualQAReport, VisualQARequest

    s = stage
    p = s.p
    s.model.limits = NS(structural_detail=1)
    monkeypatch.setenv("CBM_WORKSPACE_ROOT", str(p.root.parent))
    monkeypatch.setattr(api, "job_dir", lambda _: p.root)
    monkeypatch.setattr(service, "load_mandate", lambda *_: NS())
    monkeypatch.setattr(
        workflow, "binding", lambda *a: {"reservation": "authoring_policy/decisions/0030.json"}
    )
    monkeypatch.setattr(api, "validate_job_visual_qa_inputs", lambda *a, **k: None)
    monkeypatch.setattr(quality_paired, "validate_quality_modeling_candidate", lambda *a, **k: None)
    monkeypatch.setattr(quality_candidate, "quality_surface_blockers", lambda *a: [])

    def forbidden(*args, **kwargs):
        """Rebuilding either preserved native scene is a hard regression."""
        pytest.fail("checkpoint evaluator must reuse all six native build outputs")

    monkeypatch.setattr(api, "_build_candidate_scene", forbidden)
    p.write("authoring_policy/mandate.json", {"synthetic": True})
    (p.root / "input").mkdir(exist_ok=True)
    Image.new("RGB", (32, 32), "gray").save(p.root / "input/reference.png")

    def qa(*args, material_plan_mode, **kwargs):
        """Produce actual hash-bound QA schemas with explicitly synthetic rendered pixels."""
        assert material_plan_mode == "scene_spec_only"
        result = fixtures._fake_candidate_qa(*args, **kwargs)
        mp = Path(result["render_pass_manifest"])
        provenance = api.collect_build_provenance(
            p.root,
            p.root.name,
            scene_spec_path=kwargs["scene_spec_path"],
            material_plan_mode=material_plan_mode,
        )
        manifest = RenderPassManifest.model_validate_json(mp.read_bytes()).model_copy(
            update={
                "material_plan_mode": material_plan_mode,
                "build_fingerprint": provenance["fingerprint"],
            }
        )
        mp.write_text(manifest.model_dump_json(indent=2))
        rp = Path(result["request"])
        request = VisualQARequest.model_validate_json(rp.read_bytes()).model_copy(
            update={
                "material_plan_mode": material_plan_mode,
                "render_pass_manifest_sha256": sha256_file(mp),
            }
        )
        rp.write_text(request.model_dump_json(indent=2))
        report = Path(result["visual_qa_report"])
        payload = VisualQAReport.model_validate_json(report.read_bytes()).model_copy(
            update={"request_sha256": canonical_model_sha256(request)}
        )
        report.write_text(payload.model_dump_json(indent=2))
        return result

    monkeypatch.setattr(api, "run_scene_spec_visual_qa_snapshot", qa)
    monkeypatch.setattr(diagnostics, "run_blender", _native_diagnostics)
    decision = api.evaluate_candidate_review(
        p.root.name,
        trial_id=p.trialid,
        revision_plan_path=p.rev,
        input_fingerprint="b" * 64,
        workflow_id=p.wf,
    )
    assert decision.schema_version == "0.3.0" and decision.promotable
    assert decision.candidate_inventory.path.endswith("/topology_inventory.json")
