"""Finite quality epochs preserve paid history and price real topology separately."""

from types import SimpleNamespace as NS

import pytest
from test_authoring_continuation import scope  # noqa: F401
from test_authoring_continuation_boundary import continuation_job  # noqa: F401
from test_authoring_source_transition import plan, repaired  # noqa: F401
from test_detail_epoch import epoch_runtime, predecessor  # noqa: F401
from test_detail_epoch_successor import failed_parent  # noqa: F401
from test_material_epoch_successor import material_epoch  # noqa: F401
from test_standard_supplement import proposal, runtime  # noqa: F401

from codex_blender_modeler.authoring_policy import diagnostics, service
from codex_blender_modeler.authoring_policy.detail_epoch import (
    QualityEpochLimitsV05,
    QualityEpochParentOutcomeV05,
    QualityEpochScopeV05,
    StandardQualityEpochProposalV05,
    validate_detail_epoch_proposal,
)
from codex_blender_modeler.authoring_policy.epoch_history import make_epoch_history
from codex_blender_modeler.authoring_policy.models import AuthoringCostV01
from codex_blender_modeler.blender_artifacts import stable_json_digest


@pytest.fixture
def quality_epoch(material_epoch, monkeypatch):  # noqa: F811
    """Use exact paid V04 records; native QA validator explicitly synthetic in this fixture."""
    c = material_epoch
    e = c.e
    r = e.root
    service.publish(r / "finish/proposal.json", c.model)
    ref = service.artifact(r, r / "finish/proposal.json")
    owner = "completed-quality-parent"
    service.publish(r / f"workflows/{owner}/request.json", {"workflow_id": owner})
    target = plan(
        r,
        owner,
        intent="material_authoring",
        tools=(
            "build_scene",
            "inspect_scene",
            "inspect_materials",
            "render_material_swatches",
            "run_visual_qa",
            "promote_material_contracts",
        ),
    )
    import json

    pp = r / f"workflows/{owner}/plan.json"
    raw = json.loads(pp.read_bytes())
    raw["request_sha256"] = service.sha256_file(r / f"workflows/{owner}/request.json")
    pp.write_text(json.dumps(raw), encoding="utf8")
    target = service.sha256_file(pp)
    with e.api.detail_epoch_context(r, ref, workflow_id=owner, role="material"):
        parent = e.api.activate(r)
        paid = service.reserve(
            r,
            operation_id=owner,
            action="revise_local_material",
            target_sha256=target,
            current_source_sha256=c.model.baseline_scene.sha256,
            reason="synthetic quality parent",
            cost=AuthoringCostV01(
                build=1, inventory=2, qa_sets=1, qa_evaluations=1, promotion=1, native_calls=5
            ),
        )
        pd = r / f"authoring_policy/decisions/{paid.sequence:04d}.json"
        service.publish(
            r / f"workflows/{owner}/authoring_binding.json",
            {
                "reservation": pd.relative_to(r).as_posix(),
                "reservation_sha256": service.sha256_file(pd),
            },
        )
        state = {
            "workflow_id": owner,
            "job_id": r.name,
            "status": "completed",
            "plan_sha256": target,
        }
        service.publish(r / f"workflows/{owner}/state.json", state)
        service.close(r, paid, outcome="succeeded", result_sha256=stable_json_digest(state))
    service.publish(r / f"workflows/{owner}/qa_report.json", {"synthetic": True})
    qa = service.artifact(r, r / f"workflows/{owner}/qa_report.json")
    service.publish(
        r / f"workflows/{owner}/attempts/qa/succeeded.json",
        {
            "status": "succeeded",
            "workflow_id": owner,
            "plan_sha256": target,
            "outputs": [qa.model_dump()],
        },
    )
    service.publish(
        r / f"workflows/{owner}/review.json",
        {"synthetic": "new unresolved structural and material"},
    )
    review = service.artifact(r, r / f"workflows/{owner}/review.json")
    state = service.artifact(r, r / f"workflows/{owner}/state.json")
    monkeypatch.setattr(
        diagnostics,
        "validate_qa_review",
        lambda *a, **k: NS(
            scene_sha256=c.model.baseline_scene.sha256,
            qa_report=qa,
            findings=[
                NS(kind="structural", improved=False),
                NS(kind="local_material", improved=False),
            ],
        ),
    )
    history = make_epoch_history(e.repo, r)
    activation = service.artifact(r, r / e.api.epoch_paths(c.model)[1])
    closure = QualityEpochParentOutcomeV05(
        parent_proposal=parent,
        parent_activation=activation,
        ledger_sequence=history.ledger_sequence,
        ledger_head_sha256=history.ledger_head_sha256,
        reserved_usage=history.reserved_usage,
        findings=[review, state],
    )
    service.publish(r / "quality/outcome.json", closure)
    data = c.model.model_dump(mode="json")
    qscope = c.model.scope.model_dump()
    qscope.update(
        structural_targets=c.model.scope.surface_detail_targets,
        added_object_ids=[],
        visible_features=["plates", "bolts"],
        uv_requires_non_uv_equivalence=False,
        surface_detail_mode="exterior_geometry_and_atlas",
    )
    data.update(
        schema_version="0.5.0",
        epoch_id="quality-first",
        epoch_sequence=c.model.epoch_sequence + 1,
        parent_proposal=parent.model_dump(),
        parent_activation=activation.model_dump(),
        parent_outcome=service.artifact(r, r / "quality/outcome.json").model_dump(),
        history=history.model_dump(),
        scope=qscope,
        limits=QualityEpochLimitsV05().model_dump(),
        findings=[review.model_dump(), state.model_dump()],
        basis_review=review.model_dump(),
        parent_material_workflow_state=state.model_dump(),
    )
    return NS(e=e, model=StandardQualityEpochProposalV05.model_validate(data))


def test_quality_epoch_paid_topology_and_history(quality_epoch):
    """Real reserve/collector add sixteen paid topology calls without a UV-only counter."""
    c = quality_epoch
    e = c.e
    r = e.root
    assert (
        validate_detail_epoch_proposal(e.repo, r, c.model)["new_epoch_reserve"]["native_calls"]
        == 27
    )
    service.publish(r / "quality/proposal.json", c.model)
    ref = service.artifact(r, r / "quality/proposal.json")
    tools = ("evaluate_candidate_revision", "promote_candidate_revision")
    # Existing source-transition planner computes diagnostic_images=8 and native16.
    target = plan(r, "quality-structure", intent="revise_asset", tools=tools)
    from codex_blender_modeler.authoring_policy.source_transition import _plan_cost

    cost, _ = _plan_cost(r, "quality-structure")
    with e.api.detail_epoch_context(
        r, ref, workflow_id="quality-structure", role="structural_detail"
    ):
        e.api.activate(r)
        paid = service.reserve(
            r,
            operation_id="quality-structure",
            action="revise_structure",
            target_sha256=target,
            current_source_sha256=c.model.baseline_scene.sha256,
            reason="synthetic topology",
            cost=cost,
        )
        assert paid.schema_version == "0.6.0"
        assert paid.epoch_role == "structural_detail"
        assert (
            e.api.effective_limits(r, None)["structural_revisions"]
            == c.model.history.reserved_usage["structural_revisions"] + 1
        )
        with pytest.raises(service.AuthoringBoundaryError):
            service.reserve(
                r,
                operation_id="quality-structure-again",
                action="revise_structure",
                target_sha256=target,
                current_source_sha256=c.model.baseline_scene.sha256,
                reason="not scoped",
                cost=cost,
            )
    history = make_epoch_history(e.repo, r)
    assert (
        history.reserved_usage["structural_revisions"]
        == c.model.history.reserved_usage["structural_revisions"] + 1
    )
    assert history.reserved_usage["uv_authoring"] == c.model.history.reserved_usage["uv_authoring"]


@pytest.mark.parametrize(
    "change",
    [
        {"hidden_interior_allowed": True},
        {"uv_requires_non_uv_equivalence": True},
        {"visible_features": ["hidden_chamber"]},
        {
            "added_object_ids": ["same"],
            "structural_targets": ["same"],
            "surface_detail_targets": ["same"],
        },
    ],
)
def test_quality_scope_rejects_boundary_expansion(change):
    """No hidden geometry, fake UV-only equivalence, or existing/new-ID collision."""
    raw = (
        dict(
            uv_targets=["body"],
            surface_detail_targets=["body"],
            material_targets=["metal"],
            structural_targets=["body"],
            visible_features=["plates"],
        )
        | change
    )
    with pytest.raises(ValueError):
        QualityEpochScopeV05.model_validate(raw)


@pytest.mark.parametrize("mutation", ["native", "structure", "material", "camera", "automatic_uv"])
def test_quality_finite_limits_do_not_expand(mutation):
    """Each proposal is finite; no retries, hidden UV quota or larger reserve is inferred."""
    raw = QualityEpochLimitsV05().model_dump()
    field = {
        "structure": "structural_detail",
        "material": "local_material",
        "camera": "camera_changes",
        "automatic_uv": "uv_authoring",
    }.get(mutation)
    if mutation == "native":
        raw["resources"]["native_calls"] = 28
    else:
        raw[field] += 1
    with pytest.raises(ValueError):
        QualityEpochLimitsV05.model_validate(raw)


def test_quality_requires_both_actual_finding_kinds(quality_epoch, monkeypatch):
    """A material observation alone does not grant topology authority."""
    c = quality_epoch
    original = diagnostics.validate_qa_review

    def material_only(*args, **kwargs):
        """Omit structural evidence only for the negative control."""
        value = original(*args, **kwargs)
        value.findings = [item for item in value.findings if item.kind == "local_material"]
        return value

    monkeypatch.setattr(diagnostics, "validate_qa_review", material_only)
    with pytest.raises(ValueError, match="structural and material"):
        validate_detail_epoch_proposal(c.e.repo, c.e.root, c.model)


@pytest.mark.parametrize("structure,material", [(0, 1), (0, 2), (1, 0), (1, 1), (1, 2)])
def test_reusable_quality_limits_are_exactly_priced(structure, material):
    """The same schema supports explicitly narrower corrections, without unused generic reserve."""
    resources = AuthoringCostV01(
        build=4 * structure + material,
        inventory=4 * structure + 2 * material,
        qa_sets=2 * structure + material + 1,
        qa_evaluations=2 * structure + material + 1,
        diagnostic_images=8 * structure,
        promotion=structure + material,
        native_calls=16 * structure + 5 * material + 1,
    )
    model = QualityEpochLimitsV05(
        structural_detail=structure, local_material=material, resources=resources
    )
    assert model.resources.native_calls <= 27
    raw = model.model_dump()
    raw["resources"]["native_calls"] += 1
    with pytest.raises(ValueError, match="exact finite"):
        QualityEpochLimitsV05.model_validate(raw)


def test_quality_has_no_empty_qa_renewal():
    """A fresh epoch cannot renew itself merely to rerun QA with no unresolved correction."""
    with pytest.raises(ValueError, match="QA-only"):
        QualityEpochLimitsV05(
            structural_detail=0,
            local_material=0,
            resources=AuthoringCostV01(qa_sets=1, qa_evaluations=1, native_calls=1),
        )
