"""Quality public dispatch checks; fixtures explicitly synthetic, never native execution."""

import json
from types import SimpleNamespace as NS

import pytest
from test_authoring_continuation import scope  # noqa: F401
from test_authoring_continuation_boundary import continuation_job  # noqa: F401
from test_authoring_source_transition import plan, repaired  # noqa: F401
from test_detail_epoch import epoch_runtime, predecessor  # noqa: F401
from test_detail_epoch_successor import failed_parent  # noqa: F401
from test_material_epoch_successor import material_epoch  # noqa: F401
from test_quality_epoch import quality_epoch  # noqa: F401
from test_standard_supplement import proposal, runtime  # noqa: F401

from codex_blender_modeler.authoring_policy import detail_epoch_runtime as api
from codex_blender_modeler.authoring_policy import service
from codex_blender_modeler.authoring_policy.detail_epoch_workflow import (
    validate_quality_pair_selection,
)
from codex_blender_modeler.orchestration.detail_epoch_scope import _role


def test_role_dispatch_preserves_legacy():
    """Only the new proposal selects topology; old UV semantics remain frozen."""
    for version in ("0.1.0", "0.2.0", "0.3.0", "0.4.0"):
        assert _role("revise_asset", NS(schema_version=version)) == "uv_only"
    assert _role("revise_asset", NS(schema_version="0.5.0")) == "structural_detail"
    assert _role("material_authoring", NS(schema_version="0.5.0")) == "material"
    with pytest.raises(service.AuthoringBoundaryError):
        _role("new_asset", NS(schema_version="0.5.0"))


def test_pair_selection_exact_artifact(tmp_path, monkeypatch):
    """No ambient or legacy epoch gains companion plan authority."""
    path = tmp_path / "candidate.json"
    path.write_text("{}")
    ref = service.artifact(tmp_path, path)
    model = NS(schema_version="0.5.0", paired_modeling_plan=ref)
    monkeypatch.setattr(api, "active_context", lambda root: NS(model=model))
    assert validate_quality_pair_selection(tmp_path, ref.path, ref.sha256)
    for relative, sha in ((None, None), (ref.path, "0" * 64), ("else.json", ref.sha256)):
        with pytest.raises(service.AuthoringBoundaryError):
            validate_quality_pair_selection(tmp_path, relative, sha)
    model.paired_modeling_plan = None
    assert not validate_quality_pair_selection(tmp_path, None, None)
    with pytest.raises(service.AuthoringBoundaryError):
        validate_quality_pair_selection(tmp_path, ref.path, ref.sha256)


@pytest.mark.parametrize("paired", [False, True])
def test_public_quality_plan(request, monkeypatch, paired):
    """Real public planning uses exact paid V04 history and reserves one V06 native16 gate."""
    original_publish = service.publish

    def publish(path, value):
        """Create valid retained fixture metadata before any parent hash is frozen."""
        if path.name == "modeling_plan.json" and value == {"synthetic": "retained metadata"}:
            root = path.parent.parent
            scene = json.loads((root / "analysis/scene_spec.json").read_bytes())
            value = dict(
                schema_version="0.4.0",
                job_id=root.name,
                stage="authored",
                reference_analysis_path="analysis/reference_analysis.json",
                camera_solution_path="analysis/camera_solution.json",
                objects=[dict(id=o["id"], label=o["id"]) for o in scene["objects"]],
                assembly_consistency_policy="legacy_unbound",
            )
        return original_publish(path, value)

    monkeypatch.setattr(service, "publish", publish)
    q = request.getfixturevalue("quality_epoch")
    root = q.e.root
    monkeypatch.setenv("CBM_WORKSPACE_ROOT", str(root.parent))
    service.publish(
        root / "job.json",
        dict(
            job_id=root.name,
            mode="concept",
            scale_anchors=[],
            sources=[
                dict(
                    id="reference",
                    kind="reference",
                    path="input/reference.png",
                    sha256=service.sha256_file(root / "input/reference.png"),
                )
            ],
        ),
    )
    from codex_blender_modeler.authoring_policy import diagnostics
    from codex_blender_modeler.authoring_policy.epoch_history import make_epoch_history

    original_qa = diagnostics.validate_qa_review

    def fixture_review(*args, **kwargs):
        """Reuse declared synthetic QA, with explicit finding details for intent matching."""
        result = original_qa(*args, **kwargs)
        for finding in result.findings:
            finding.defect = "fixture_missing_detail"
            finding.strategy = "baseline"
            finding.evidence = []
        return result

    monkeypatch.setattr(diagnostics, "validate_qa_review", fixture_review)
    monkeypatch.setattr(diagnostics, "validate_review", fixture_review)
    changes = {}
    if paired:
        candidate = root / "analysis/quality_candidate_model.json"
        raw_model = json.loads((root / "analysis/modeling_plan.json").read_bytes())
        raw_model["global_notes"] = ["Synthetic explicit exterior topology and UV plan."]
        service.publish(candidate, raw_model)
        ref = service.artifact(root, candidate)
        details = root / "analysis/geometry_appearance_decisions.json"
        old = json.loads(candidate.read_bytes())
        service.publish(
            details,
            dict(
                source_modeling_sha256=q.model.retained_modeling_plan.sha256,
                candidate_modeling_sha256=ref.sha256,
                removed_stale_decision_ids=[],
                geometry_object_ids=[o["id"] for o in old["objects"]],
                atlas_detail_ids=[],
                decisions=[
                    dict(id="geometry_" + target, object_id=target, representation="geometry")
                    for target in q.model.scope.structural_targets
                ],
            ),
        )
        changes.update(
            paired_modeling_plan=ref, geometry_appearance_decisions=service.artifact(root, details)
        )
    model = q.model.model_copy(
        update={
            **changes,
            "history": make_epoch_history(q.e.repo, root),
        }
    )
    service.publish(root / "quality/public.json", model)
    epoch = service.artifact(root, root / "quality/public.json")
    frozen = root / "quality/baseline.json"
    frozen.write_bytes((root / "analysis/scene_spec.json").read_bytes())
    service.publish(
        root / "quality/intent.json",
        dict(
            schema_version="0.1.0",
            job_id=root.name,
            purpose="structural",
            baseline_scene=service.artifact(root, frozen).model_dump(),
            basis_review=model.basis_review.model_dump(),
            target_ids=model.scope.structural_targets,
            hypothesis="Explicit synthetic fixture exterior topology correction",
            defect="fixture_missing_detail",
            previous_strategy="baseline",
            proposed_strategy="baseline",
        ),
    )
    from codex_blender_modeler.orchestration import service as workflows

    state = workflows.plan_workflow(
        request_text="Synthetic exterior geometry correction, no native execution",
        job_id=root.name,
        intent="revise_asset",
        scope="geometry_only",
        revision_strategy="candidate_review",
        delivery_scope="preview_only",
        authoring_revision_intent_path="quality/intent.json",
        authoring_detail_epoch_path=epoch.path,
        paired_modeling_plan_path=model.paired_modeling_plan.path if paired else None,
        paired_modeling_plan_sha256=model.paired_modeling_plan.sha256 if paired else None,
    )
    folder = root / "workflows" / state.workflow_id
    staged = json.loads((folder / "plan.json").read_bytes())
    author = next(s for s in staged["steps"] if s["step_id"] == "revision.author")
    assert "V05 exterior" in author["instructions"][0]
    binding = json.loads((folder / "authoring_binding.json").read_bytes())
    decision = service.parse_decision((root / binding["reservation"]).read_bytes())
    assert decision.schema_version == "0.6.0"
    assert decision.action == "revise_structure" and decision.epoch_role == "structural_detail"
    assert decision.cost.native_calls == 16 and not decision.human_approval
    assert not list((folder / "attempts").rglob("*.json"))
    assert (
        workflows.get_workflow_status(root.name, state.workflow_id)["workflow_id"]
        == state.workflow_id
    )
    count = len(list((root / "authoring_policy/decisions").glob("*.json")))
    assert count == decision.sequence
    assert service.parse_decision((root / binding["reservation"]).read_bytes()) == decision


@pytest.mark.parametrize(
    "target,path,value",
    [
        ("camera", ["ortho_scale"], 4),
        ("material", ["roughness"], 0.5),
        ("object", ["transform", "location"], [0, 0, 0]),
        ("object", ["modifiers"], []),
        ("scene", ["metadata"], {}),
    ],
)
def test_quality_payload_rejects_non_geometry(tmp_path, target, path, value):
    """New topology authority cannot hide unrelated edits in its RevisionPlan."""
    from codex_blender_modeler.authoring_policy.detail_epoch_workflow import (
        _guard_quality_revision_payload,
    )

    location = tmp_path / "workflows/w/artifacts/r/revision_plan.json"
    location.parent.mkdir(parents=True)
    operation = dict(op="set", target_type=target, path=path, value=value, reason="fixture")
    if target in {"object", "material"}:
        operation["target_id"] = "target"
    location.write_text(
        json.dumps(
            dict(
                job_id=tmp_path.name,
                base_spec_sha256="a" * 64,
                request="Synthetic boundary check",
                operations=[operation],
                acceptance_criteria=["No unrelated changes"],
            )
        )
    )
    intent = NS(baseline_scene=NS(sha256="a" * 64), target_ids=["target"])
    model = NS(scope=NS(structural_targets=["target"], added_object_ids=[], material_targets=[]))
    with pytest.raises(service.AuthoringBoundaryError, match="exceeds exterior"):
        _guard_quality_revision_payload(tmp_path, "w", intent, model)
