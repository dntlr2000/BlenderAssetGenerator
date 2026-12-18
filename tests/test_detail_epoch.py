"""Full cumulative history and explicit UV successor scope never reset failed use."""

import json
from types import SimpleNamespace

import pytest
from test_authoring_continuation import scope  # noqa:F401
from test_authoring_continuation_boundary import continuation_job  # noqa:F401
from test_authoring_source_transition import plan, repaired  # noqa:F401
from test_standard_supplement import proposal, runtime  # noqa:F401

from codex_blender_modeler.authoring_policy import service
from codex_blender_modeler.authoring_policy.detail_epoch import (
    DetailEpochLimitsV02,
    DetailEpochParentOutcomeV02,
    DetailEpochScopeV02,
    StandardDetailEpochProposalV02,
    validate_detail_epoch_proposal,
)
from codex_blender_modeler.authoring_policy.epoch_history import (
    make_epoch_history,
    validate_epoch_history,
)
from codex_blender_modeler.authoring_policy.models import AuthoringCostV01


@pytest.fixture
def predecessor(runtime):  # noqa:F811
    """Create actual hashed synthetic V04 failed history, not a claimed production success."""
    root, api = runtime.root, runtime.api
    target = plan(root, "parent-qa")
    with api.supplement_context(root, runtime.artifact, workflow_id="parent-qa", role="final_qa"):
        api.activate(root)
        decision = service.reserve(
            root,
            operation_id="parent-qa",
            action="qa",
            target_sha256=target,
            current_source_sha256=runtime.value.baseline_scene.sha256,
            reason="fixture",
            cost=AuthoringCostV01(qa_sets=1, qa_evaluations=1, native_calls=1),
        )
        service.close(root, decision, outcome="failed", result_sha256="c" * 64)
    history = make_epoch_history(runtime.repo, root)
    service.publish(root / "epoch_inputs/finding.json", {"finding": "synthetic actual UV absence"})
    finding = service.artifact(root, root / "epoch_inputs/finding.json")
    parent_proposal = service.artifact(root, root / api.SINGLETON)
    parent_activation = service.artifact(root, root / api.ACTIVATION)
    closure = DetailEpochParentOutcomeV02(
        parent_proposal=parent_proposal,
        parent_activation=parent_activation,
        ledger_sequence=history.ledger_sequence,
        ledger_head_sha256=history.ledger_head_sha256,
        reserved_usage=history.reserved_usage,
        outcome="scope_inadequate_for_new_uv_evidence",
        findings=[finding],
    )
    service.publish(root / "epoch_inputs/parent_outcome.json", closure)
    model = StandardDetailEpochProposalV02(
        epoch_id="uv-first",
        epoch_sequence=1,
        job_id=root.name,
        original_request=runtime.value.original_request,
        original_request_sha256=runtime.value.original_request_sha256,
        continuation_authority_excerpt=runtime.value.continuation_authority_excerpt,
        mandate=runtime.value.mandate,
        reference=runtime.value.reference,
        parent_proposal=parent_proposal,
        parent_activation=parent_activation,
        parent_outcome=service.artifact(root, root / "epoch_inputs/parent_outcome.json"),
        baseline_scene=runtime.value.baseline_scene,
        source_before=runtime.value.proposed_source_sha256,
        proposed_source_sha256=service.source_digest(),
        source_validation=runtime.value.source_validation,
        reason="UV absent, appearance detail omitted",
        findings=[finding],
        history=history,
        scope=DetailEpochScopeV02(
            uv_targets=runtime.value.target_ids,
            surface_detail_targets=runtime.value.target_ids,
            material_targets=[
                obj["material_id"]
                for obj in json.loads((root / "analysis/scene_spec.json").read_bytes())["objects"]
                if obj["id"] in runtime.value.target_ids
            ],
        ),
        limits=DetailEpochLimitsV02(),
    )
    return SimpleNamespace(root=root, repo=runtime.repo, model=model, history=history)


def test_complete_v04_history_and_proposal_readonly(predecessor):
    """Failed V04 use stays charged and old singleton/activation are never replaced."""
    p = predecessor
    before = {f: f.read_bytes() for f in p.root.rglob("*") if f.is_file()}
    assert p.history.reserved_usage["native_calls"] == 51
    assert len(validate_epoch_history(p.root, p.history)) == 2
    result = validate_detail_epoch_proposal(p.repo, p.root, p.model)
    assert result["executable"] is False
    assert result["new_epoch_reserve"]["native_calls"] == 27
    assert all(f.read_bytes() == raw for f, raw in before.items())


@pytest.mark.parametrize(
    "change", ["refund", "parent_source", "false_approval", "camera", "overspend"]
)
def test_epoch_rejects_widening(predecessor, change):
    """No scope relabeling, source lie, refund or fabricated human approval is accepted."""
    p = predecessor
    data = p.model.model_dump(mode="json")
    if change == "refund":
        data["history"]["reserved_usage"]["native_calls"] = 0
    if change == "parent_source":
        data["source_before"] = "f" * 64
    if change == "false_approval":
        data["human_approval"] = True
    if change == "camera":
        data["scope"]["camera_changes"] = True
    if change == "overspend":
        data["limits"]["resources"]["native_calls"] = 41
    with pytest.raises((ValueError, service.AuthoringBoundaryError)):
        model = StandardDetailEpochProposalV02.model_validate_json(json.dumps(data))
        validate_detail_epoch_proposal(p.repo, p.root, model)


@pytest.fixture
def epoch_runtime(predecessor, monkeypatch):
    """Use isolated host receipt and full-history fixtures for the explicit first successor."""
    from codex_blender_modeler.authoring_policy import detail_epoch_runtime as api

    monkeypatch.setattr(api, "get_settings", lambda: SimpleNamespace(repo_root=predecessor.repo))
    path = predecessor.root / "epoch_inputs/proposal.json"
    service.publish(path, predecessor.model)
    return SimpleNamespace(
        **vars(predecessor), api=api, artifact=service.artifact(predecessor.root, path)
    )


def test_epoch_activation_keeps_parent_and_v05_new_quota(epoch_runtime):
    """A child retains old failures, charges UV separately, and never uses old residual capacity."""
    e = epoch_runtime
    root = e.root
    api = e.api
    parent = (root / "authoring_policy/supplement.json").read_bytes()
    activation = (root / "authoring_policy/supplement_activation.json").read_bytes()
    target = plan(
        root,
        "uv-first-op",
        intent="revise_asset",
        tools=("evaluate_candidate_revision", "promote_candidate_revision"),
    )
    with api.detail_epoch_context(root, e.artifact, workflow_id="uv-first-op", role="uv_only"):
        first = api.activate(root)
        assert api.activate(root) == first
        decision = service.reserve(
            root,
            operation_id="uv-first-op",
            action="author_uv",
            target_sha256=target,
            current_source_sha256=e.model.baseline_scene.sha256,
            reason="fixture explicit UV",
            cost=AuthoringCostV01(
                build=4,
                inventory=4,
                qa_sets=2,
                qa_evaluations=2,
                diagnostic_images=8,
                promotion=1,
                native_calls=16,
            ),
        )
        assert decision.schema_version == "0.5.0" and decision.action == "author_uv"
        items = service.decisions(root, service.load_mandate(root))
        assert service.usage(items)["native_calls"] == 67
        assert service.usage(items)["uv_authoring"] == 1
        assert service.usage(items)["structural_revisions"] == 0
        service.close(root, decision, outcome="failed", result_sha256="e" * 64)
    assert (root / "authoring_policy/supplement.json").read_bytes() == parent
    assert (root / "authoring_policy/supplement_activation.json").read_bytes() == activation


def test_parent_cannot_have_two_children(epoch_runtime):
    """A second epoch ID cannot claim another budget from the same immutable predecessor."""
    e = epoch_runtime
    api = e.api
    root = e.root
    with api.detail_epoch_context(root, e.artifact):
        api.activate(root)
    data = e.model.model_dump(mode="json")
    data["epoch_id"] = "competing"
    other = StandardDetailEpochProposalV02.model_validate_json(json.dumps(data))
    path = root / "epoch_inputs/other.json"
    service.publish(path, other)
    with pytest.raises((ValueError, service.AuthoringBoundaryError)):
        with api.detail_epoch_context(root, service.artifact(root, path)):
            api.activate(root)


@pytest.mark.parametrize("tamper", ["source", "parent", "scene", "outcome"])
def test_active_epoch_rejects_changes(epoch_runtime, monkeypatch, tamper):
    """Active child authority fails closed on changed source, predecessor, scene or closure."""
    e = epoch_runtime
    root = e.root
    api = e.api
    with api.detail_epoch_context(root, e.artifact):
        api.activate(root)
    if tamper == "source":
        monkeypatch.setattr(service, "source_digest", lambda: "f" * 64)
    elif tamper == "parent":
        (root / "authoring_policy/supplement_activation.json").write_text("{}")
    elif tamper == "outcome":
        (root / e.model.parent_outcome.path).write_text("{}")
    else:
        raw = json.loads((root / "analysis/scene_spec.json").read_bytes())
        raw["job_id"] = "wrong"
        (root / "analysis/scene_spec.json").write_text(json.dumps(raw))
    with pytest.raises((ValueError, service.AuthoringBoundaryError, FileNotFoundError)):
        with api.detail_epoch_context(root, e.artifact):
            pass


def test_child_blocks_parent_unspent_capacity(epoch_runtime):
    """Once child exists, old remaining quota cannot be drawn concurrently as extra reserve."""
    from codex_blender_modeler.authoring_policy import supplement_runtime as legacy

    e = epoch_runtime
    root = e.root
    with e.api.detail_epoch_context(root, e.artifact):
        e.api.activate(root)
    parent_art = service.artifact(root, root / "authoring_policy/supplement.json")
    target = plan(root, "old-extra")
    with legacy.supplement_context(root, parent_art, workflow_id="old-extra", role="final_qa"):
        with pytest.raises(service.AuthoringBoundaryError, match="superseded"):
            service.reserve(
                root,
                operation_id="old-extra",
                action="qa",
                target_sha256=target,
                current_source_sha256=e.model.baseline_scene.sha256,
                reason="fixture",
                cost=AuthoringCostV01(qa_sets=1, qa_evaluations=1, native_calls=1),
            )


@pytest.mark.parametrize("change", [None, "uv_present", "wrong_job", "no_success"])
def test_uv_need_requires_native_absence_evidence(tmp_path, monkeypatch, change):
    """Unit-check UV absence proof; mocked context is not production execution authority."""
    from codex_blender_modeler.authoring_policy import detail_epoch_runtime
    from codex_blender_modeler.authoring_policy.models import AuthoringArtifactV01
    from codex_blender_modeler.authoring_policy.revision_intent import _validate_uv_need

    root = tmp_path / "fixture"
    workflow = root / "workflows/wf-check"
    workflow.mkdir(parents=True)
    review_path = workflow / "review.json"
    review_path.write_text("{}")
    review_artifact = service.artifact(root, review_path)
    inv_path = workflow / "inventory.json"
    inv = {
        "job_id": root.name,
        "blender_version": "5.0.1",
        "objects": [{"cbm_id": "armor", "uv_layers": [], "active_uv": None}],
    }
    if change == "uv_present":
        inv["objects"][0]["uv_layers"] = ["UVMap"]
    if change == "wrong_job":
        inv["job_id"] = "other"
    inv_path.write_text(json.dumps(inv))
    inv_artifact = service.artifact(root, inv_path)
    attempt = workflow / "attempts/step/one.json"
    attempt.parent.mkdir(parents=True)
    attempt.write_text(
        json.dumps(
            {
                "status": "failed" if change == "no_success" else "succeeded",
                "outputs": [inv_artifact.model_dump()],
            }
        )
    )
    context = SimpleNamespace(
        role="uv_only",
        model=SimpleNamespace(
            findings=[review_artifact, inv_artifact], scope=SimpleNamespace(uv_targets=["armor"])
        ),
    )
    monkeypatch.setattr(detail_epoch_runtime, "active_context", lambda root: context)
    intent = SimpleNamespace(
        basis_review=review_artifact,
        target_ids=["armor"],
        baseline_scene=AuthoringArtifactV01(path="frozen/scene.json", sha256="a" * 64),
        defect="missing UV",
        previous_strategy="baseline",
    )
    review = SimpleNamespace(
        scene_sha256="a" * 64,
        findings=[SimpleNamespace(defect="missing UV", strategy="baseline", kind="local_material")],
    )
    if change is None:
        _validate_uv_need(root, intent, review, {"qa_request": {}})
    else:
        with pytest.raises(service.AuthoringBoundaryError):
            _validate_uv_need(root, intent, review, {"qa_request": {}})


@pytest.mark.parametrize("bad_material", ["demo.custom_pyramid", "missing-material"])
def test_material_scope_rejects_object_ids_and_unknown_materials(predecessor, bad_material):
    """Material scope has a distinct SceneSpec material-ID namespace."""
    data = predecessor.model.model_dump(mode="json")
    data["scope"]["material_targets"] = [bad_material]
    changed = StandardDetailEpochProposalV02.model_validate_json(json.dumps(data))
    with pytest.raises(ValueError, match="material target"):
        validate_detail_epoch_proposal(predecessor.repo, predecessor.root, changed)


def test_metadata_target_ids_are_objects_not_materials(predecessor):
    """An allowed material cannot stand in for an appearance parent object ID."""
    p = predecessor
    data = p.model.model_dump(mode="json")
    data["appearance_metadata_append"] = {
        "baseline_modeling_plan": data["baseline_scene"],
        "candidate_modeling_plan": data["baseline_scene"],
        "added_detail_ids": ["atlas.fixture"],
        "target_ids": data["scope"]["material_targets"],
    }
    changed = StandardDetailEpochProposalV02.model_validate_json(json.dumps(data))
    with pytest.raises(ValueError, match="metadata append targets"):
        validate_detail_epoch_proposal(p.repo, p.root, changed)
