# ruff: noqa: F811
"""Synthetic scope and inventory checks; no Blender execution or original job writes."""

import copy
import json
from types import SimpleNamespace

import pytest
from test_uv_candidate_equivalence import pair  # noqa: F401, F811

from codex_blender_modeler.auto_revision.quality_candidate import (
    prove_quality_scope,
    verify_quality_inventory,
)
from codex_blender_modeler.models import SceneSpec


def prove(pair):
    """Exercise strict scope on a synthetic closed cube with explicit V02 UV payload."""
    obj = pair.after["objects"][0]
    epoch = SimpleNamespace(
        schema_version="0.5.0",
        limits=SimpleNamespace(structural_detail=1),
        scope=SimpleNamespace(
            structural_targets=[obj["id"]],
            added_object_ids=[],
            material_targets=[obj["material_id"]],
            visible_features=["plates"],
        ),
    )
    return prove_quality_scope(
        pair.root,
        SceneSpec.model_validate(pair.before),
        SceneSpec.model_validate(pair.after),
        epoch,
    )


def test_quality_native_mesh_and_uv_proof(pair):
    """Real payload validation plus synthetic native inventory detects tampering."""
    proof = prove(pair)
    identifier, evidence = next(iter(proof["objects"].items()))
    obj = dict(
        cbm_id=identifier,
        type="MESH",
        vertices=evidence["vertices"],
        polygons=evidence["polygons"],
        active_uv="UVMap",
        uv_layers=[copy.deepcopy(evidence["uv_metrics"])],
        polygon_topology=dict(
            authored=dict(degenerate_faces=0), evaluated=dict(degenerate_faces=0)
        ),
    )
    inv = pair.root / "native_synthetic.json"
    val = pair.root / "validation_synthetic.json"
    val.write_text('{"ok":true}')
    inv.write_text(json.dumps(dict(objects=[obj])))
    verify_quality_inventory(proof, inv, val)
    obj["polygon_topology"]["evaluated"]["degenerate_faces"] = 1
    inv.write_text(json.dumps(dict(objects=[obj])))
    with pytest.raises(ValueError, match="degenerate"):
        verify_quality_inventory(proof, inv, val)


@pytest.mark.parametrize("change", ["camera", "material", "transform", "missing", "uv"])
def test_quality_scope_rejects_unfunded_or_invalid_change(pair, change):
    """Exterior authority does not permit other changes or malformed UV coordinates."""
    if change == "camera":
        pair.after["camera"]["ortho_scale"] *= 1.1
    elif change == "material":
        pair.after["materials"][0]["roughness"] = 0.17
    elif change == "transform":
        pair.after["objects"][0]["transform"]["location"][0] += 1
    elif change == "missing":
        pair.before["objects"].append(copy.deepcopy(pair.before["objects"][0]))
        pair.before["objects"][-1]["id"] = "unfunded"
    else:
        pair.payload["loop_uvs"][0][0] = 1.5
        pair.path.write_text(json.dumps(pair.payload))
    with pytest.raises(ValueError):
        prove(pair)


@pytest.fixture
def visual_pair(tmp_path):
    """Synthetic hashed manifests isolate the positive visual gate; not native evidence."""
    from codex_blender_modeler.auto_revision.candidate_review_models import (
        AuthoringQualityCandidateDecisionV03,
        CandidateReviewArtifact,
    )
    from codex_blender_modeler.workspace import sha256_file

    artifacts = []
    evidence = []
    for side in ("baseline", "candidate"):
        images = [
            dict(path=f"{side}/{view}.png", sha256=str(i + 1) * 64)
            for i, view in enumerate(("rear", "top", "end_left", "end_right"))
        ]
        path = tmp_path / f"{side}.json"
        path.write_text(json.dumps(dict(images=images)))
        artifacts.append(CandidateReviewArtifact(path=path.name, sha256=sha256_file(path)))
        evidence.extend(SimpleNamespace(**item) for item in images)
    decision = AuthoringQualityCandidateDecisionV03.model_construct(
        baseline_authoring_diagnostics=artifacts[0],
        candidate_authoring_diagnostics=artifacts[1],
        comparison_conditions=CandidateReviewArtifact(path="conditions.json", sha256="a" * 64),
        candidate_scene_spec=CandidateReviewArtifact(path="candidate.json", sha256="b" * 64),
    )
    finding = SimpleNamespace(
        kind="structural",
        improved=True,
        regression=False,
        evidence=evidence,
        comparison_conditions_sha256="a" * 64,
    )
    review = SimpleNamespace(comparison="improved", candidate_sha256="b" * 64, findings=[finding])
    return tmp_path, decision, review


def test_visual_gate_requires_all_views_and_actual_improvement(visual_pair):
    """Synthetic eligibility cannot replace an explicit improved structural finding."""
    from codex_blender_modeler.auto_revision.quality_candidate import validate_quality_visual_review

    root, decision, review = visual_pair
    validate_quality_visual_review(root, decision, review)
    review.findings[0].improved = False
    with pytest.raises(ValueError, match="improved structural"):
        validate_quality_visual_review(root, decision, review)
    review.findings[0].improved = True
    review.findings[0].evidence.pop()
    with pytest.raises(ValueError, match="eight"):
        validate_quality_visual_review(root, decision, review)


def test_visual_gate_rejects_wrong_conditions_and_regression(visual_pair):
    """Positive labels cannot hide mixed comparison conditions or a regressed finding."""
    from codex_blender_modeler.auto_revision.quality_candidate import validate_quality_visual_review

    root, decision, review = visual_pair
    review.findings[0].comparison_conditions_sha256 = "f" * 64
    with pytest.raises(ValueError, match="conditions"):
        validate_quality_visual_review(root, decision, review)
    review.findings[0].regression = True
    with pytest.raises(ValueError, match="structural"):
        validate_quality_visual_review(root, decision, review)


def test_neutral_build_mode_is_explicit(tmp_path, monkeypatch):
    """The synthetic runner must see an explicit neutral flag only for the selected build."""
    from codex_blender_modeler.auto_revision import candidate_review_service as service

    calls = []

    def fake_run(script, args, **kwargs):
        """Record commands and synthesize validation, never start Blender."""
        calls.append((script, args))
        if script == "validate_scene.py":
            from pathlib import Path

            Path(args[args.index("--output") + 1]).write_text('{"ok":true}')

    monkeypatch.setattr(service, "run_blender", fake_run)
    service._build_candidate_scene(
        tmp_path, tmp_path / "scene.json", tmp_path / "build", material_plan_mode="scene_spec_only"
    )
    assert calls[0][1][-2:] == ["--material-plan-mode", "scene_spec_only"]


def test_quality_evaluator_neutral_dispatch_and_typed_evidence(pair, monkeypatch):
    """Exercise real evaluator evidence validators with synthetic authority and native IO."""
    from pathlib import Path

    import test_candidate_review as fixtures
    from PIL import Image
    from test_authoring_promotion import _native_diagnostics

    from codex_blender_modeler.authoring_policy import (
        detail_epoch,
        detail_epoch_runtime,
        diagnostics,
        service,
        workflow,
    )
    from codex_blender_modeler.auto_revision import candidate_review_service as api
    from codex_blender_modeler.auto_revision import quality_candidate as quality
    from codex_blender_modeler.qa.hashing import canonical_model_sha256
    from codex_blender_modeler.qa.models import RenderPassManifest, VisualQAReport, VisualQARequest
    from codex_blender_modeler.revision import RevisionOperation, RevisionPlan
    from codex_blender_modeler.workspace import sha256_file

    root = pair.root
    monkeypatch.setenv("CBM_WORKSPACE_ROOT", str(root.parent))
    monkeypatch.setattr(service, "load_mandate", lambda *_: SimpleNamespace())
    before = SceneSpec.model_validate(pair.before).model_copy(update={"job_id": root.name})
    after = SceneSpec.model_validate(pair.after).model_copy(update={"job_id": root.name})
    canonical = root / "analysis/scene_spec.json"
    canonical.parent.mkdir()
    canonical.write_text(before.model_dump_json(indent=2))
    (root / "input").mkdir()
    Image.new("RGB", (32, 32), "gray").save(root / "input/reference.png")
    (root / "authoring_policy").mkdir()
    (root / "authoring_policy/mandate.json").write_text("{}")
    (root / "epoch.json").write_text('{"synthetic_authority":true}')
    (root / "reservation.json").write_text('{"synthetic_authority":true}')
    model = SimpleNamespace(
        schema_version="0.5.0",
        limits=SimpleNamespace(structural_detail=1),
        scope=SimpleNamespace(
            structural_targets=[before.objects[0].id],
            added_object_ids=[],
            material_targets=[before.objects[0].material_id],
            visible_features=["plates"],
        ),
    )
    reserved = SimpleNamespace(
        schema_version="0.6.0",
        action="revise_structure",
        epoch_role="structural_detail",
        operation_id="wf-quality",
        human_approval=False,
        epoch=service.artifact(root, root / "epoch.json"),
    )
    monkeypatch.setattr(api, "job_dir", lambda _: root)
    monkeypatch.setattr(workflow, "binding", lambda *_: {"reservation": "reservation.json"})
    monkeypatch.setattr(service, "parse_decision", lambda _: reserved)
    monkeypatch.setattr(detail_epoch, "parse_detail_epoch", lambda _: model)
    monkeypatch.setattr(
        detail_epoch_runtime,
        "active_context",
        lambda _: SimpleNamespace(workflow_id="wf-quality", role="structural_detail", model=model),
    )
    monkeypatch.setattr(api, "validate_job_visual_qa_inputs", lambda *a, **k: None)
    # Paired-model authority has its own integration tests; this test isolates evaluator evidence.
    import sys

    paired = sys.modules.get("codex_blender_modeler.authoring_policy.quality_paired")
    if paired is None:
        import types

        paired = types.ModuleType("codex_blender_modeler.authoring_policy.quality_paired")
        paired.validate_quality_modeling_candidate = lambda *a, **k: None
        monkeypatch.setitem(sys.modules, paired.__name__, paired)
    else:
        monkeypatch.setattr(paired, "validate_quality_modeling_candidate", lambda *a, **k: None)
    monkeypatch.setattr(quality, "quality_surface_blockers", lambda *a: [])
    revision = RevisionPlan(
        job_id=root.name,
        base_spec_sha256=sha256_file(canonical),
        request="synthetic exterior detail",
        acceptance_criteria=["actual paired improvement"],
        operations=[
            RevisionOperation(
                op="set",
                target_type="object",
                target_id=before.objects[0].id,
                path=["geometry"],
                value=after.objects[0].geometry.model_dump(mode="json"),
                reason="synthetic declared geometry",
            )
        ],
    )
    plan = root / "revision.json"
    plan.write_text(revision.model_dump_json(indent=2))
    proof = quality.prove_quality_scope(root, before, after, model)

    def build(root, spec, out, *, material_plan_mode, include_topology):
        """Produce declared synthetic counts and UV bindings while checking neutral selection."""
        assert material_plan_mode == "scene_spec_only" and include_topology
        paths = fixtures._fake_candidate_build(root, spec, out)
        identifier, evidence = next(iter(proof["objects"].items()))
        obj = dict(
            cbm_id=identifier,
            type="MESH",
            vertices=evidence["vertices"],
            polygons=evidence["polygons"],
            active_uv="UVMap",
            uv_layers=[evidence["uv_metrics"]],
            polygon_topology=dict(
                authored=dict(degenerate_faces=0), evaluated=dict(degenerate_faces=0)
            ),
        )
        paths[1].write_text(json.dumps(dict(objects=[obj])))
        return paths

    def qa(*args, material_plan_mode, **kwargs):
        """Keep native rendering synthetic, but generate real hash-bound neutral QA records."""
        assert material_plan_mode == "scene_spec_only"
        result = fixtures._fake_candidate_qa(*args, **kwargs)
        mp = Path(result["render_pass_manifest"])
        manifest = RenderPassManifest.model_validate_json(mp.read_bytes()).model_copy(
            update={"material_plan_mode": material_plan_mode}
        )
        provenance = api.collect_build_provenance(
            root,
            root.name,
            scene_spec_path=kwargs["scene_spec_path"],
            material_plan_mode=material_plan_mode,
        )
        manifest = manifest.model_copy(update={"build_fingerprint": provenance["fingerprint"]})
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

    monkeypatch.setattr(api, "_build_candidate_scene", build)
    monkeypatch.setattr(api, "run_scene_spec_visual_qa_snapshot", qa)
    monkeypatch.setattr(diagnostics, "run_blender", _native_diagnostics)
    decision = api.evaluate_candidate_review(
        root.name,
        trial_id="quality",
        revision_plan_path=plan,
        input_fingerprint="a" * 64,
        workflow_id="wf-quality",
    )
    assert decision.schema_version == "0.3.0"
    assert decision.promotable and decision.paired_visual_review_required
    assert not decision.material_readiness
    assert sha256_file(canonical) == revision.base_spec_sha256


@pytest.mark.parametrize("variant", ["new_undeclared", "global", "modifier", "unknown_target"])
def test_quality_revision_guard_is_narrow(pair, variant):
    """The new gate cannot turn an exterior scope into arbitrary scene editing."""
    from codex_blender_modeler.auto_revision.quality_candidate import validate_quality_revision_plan
    from codex_blender_modeler.revision import RevisionOperation, RevisionPlan
    from codex_blender_modeler.workspace import sha256_file

    before = SceneSpec.model_validate(pair.before)
    obj = before.objects[0]
    model = SimpleNamespace(scope=SimpleNamespace(structural_targets=[obj.id], added_object_ids=[]))
    fields = dict(
        op="set",
        target_type="object",
        target_id=obj.id,
        path=["geometry"],
        value=pair.after["objects"][0]["geometry"],
        reason="synthetic scope check",
    )
    if variant == "new_undeclared":
        fields.update(
            op="append", target_type="scene", target_id=None, path=["objects"], value=dict(id="new")
        )
    elif variant == "global":
        fields.update(target_type="camera", target_id=None, path=["ortho_scale"], value=5)
    elif variant == "modifier":
        fields.update(path=["modifiers"], value=[])
    else:
        fields.update(target_id="other")
    plan = RevisionPlan(
        job_id=before.job_id,
        base_spec_sha256=sha256_file(pair.root / "scene_spec.json"),
        request="synthetic check",
        operations=[RevisionOperation(**fields)],
        acceptance_criteria=["unchanged safety boundaries"],
    )
    with pytest.raises(ValueError):
        validate_quality_revision_plan(plan, before, model)


def test_quality_cannot_replace_visual_policy_gate_with_legacy_approval(tmp_path, monkeypatch):
    """A .3 decision never records or consumes a legacy human-approval surrogate."""
    from codex_blender_modeler.auto_revision import candidate_review_service as api
    from codex_blender_modeler.workspace import sha256_file

    root = tmp_path
    trial = root / "qa/candidate_reviews/trial"
    trial.mkdir(parents=True)
    path = trial / "decision_manifest.json"
    path.write_text('{"synthetic":true}')
    (trial / "promotion_approval.json").write_text('{"synthetic":true}')
    monkeypatch.setattr(api, "job_dir", lambda _: root)
    monkeypatch.setattr(
        api,
        "validate_candidate_review_decision",
        lambda *a, **k: SimpleNamespace(
            comparison_kind="exterior_detail_improved", promotable=True
        ),
    )
    with pytest.raises(PermissionError, match="funded policy"):
        api.approve_candidate_review(root.name, "trial", decision_sha256=sha256_file(path))
    with pytest.raises(PermissionError, match="legacy approval"):
        api.validate_candidate_review_approval(root, "trial", require_current_sources=True)
