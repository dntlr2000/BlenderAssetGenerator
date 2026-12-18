"""Finite V04 material-only epoch fixtures; actual native proof is tested read-only separately."""

from types import SimpleNamespace as NS

import pytest
from test_authoring_continuation import scope  # noqa:F401
from test_authoring_continuation_boundary import continuation_job  # noqa:F401
from test_authoring_source_transition import plan, repaired  # noqa:F401
from test_detail_epoch import epoch_runtime, predecessor  # noqa:F401
from test_detail_epoch_successor import failed_parent  # noqa:F401
from test_standard_supplement import proposal, runtime  # noqa:F401

from codex_blender_modeler.authoring_policy import service
from codex_blender_modeler.authoring_policy.detail_epoch import (
    DetailEpochParentOutcomeV04,
    MaterialFinishLimitsV01,
    StandardMaterialEpochProposalV04,
    validate_detail_epoch_proposal,
)
from codex_blender_modeler.authoring_policy.epoch_history import make_epoch_history
from codex_blender_modeler.authoring_policy.models import AuthoringCostV01
from codex_blender_modeler.authoring_policy.supplement import SupplementSourceValidationV01
from codex_blender_modeler.blender_artifacts import stable_json_digest


@pytest.fixture
def material_epoch(failed_parent, monkeypatch):  # noqa:F811
    """Build real hashed paid parent records, with explicitly synthetic visual/native evidence."""
    f = failed_parent
    e = f.e
    r = e.root
    service.publish(r / "next/v03.json", f.model)
    parent = service.artifact(r, r / "next/v03.json")
    workflow = "parent-material"
    tools = [
        "build_scene",
        "inspect_scene",
        "inspect_materials",
        "render_material_swatches",
        "run_visual_qa",
        "promote_material_contracts",
    ]
    service.publish(r / f"workflows/{workflow}/request.json", {"workflow_id": workflow})
    p = {
        "workflow_id": workflow,
        "job_id": r.name,
        "intent": "material_authoring",
        "request_sha256": service.sha256_file(r / f"workflows/{workflow}/request.json"),
        "steps": [
            {"step_id": f"step{i}", "execution_mode": "host", "tool_name": tool}
            for i, tool in enumerate(tools)
        ],
    }
    service.publish(r / f"workflows/{workflow}/plan.json", p)
    with e.api.detail_epoch_context(r, parent, workflow_id=workflow, role="material"):
        published = e.api.activate(r)
        paid = service.reserve(
            r,
            operation_id=workflow,
            action="revise_local_material",
            target_sha256=service.sha256_file(r / f"workflows/{workflow}/plan.json"),
            current_source_sha256=f.model.baseline_scene.sha256,
            reason="synthetic material",
            cost=AuthoringCostV01(
                build=1, inventory=2, qa_sets=1, qa_evaluations=1, promotion=1, native_calls=5
            ),
        )
        pd = r / f"authoring_policy/decisions/{paid.sequence:04d}.json"
        service.publish(
            r / f"workflows/{workflow}/authoring_binding.json",
            {
                "reservation": pd.relative_to(r).as_posix(),
                "reservation_sha256": service.sha256_file(pd),
            },
        )
        state = {
            "job_id": r.name,
            "workflow_id": workflow,
            "status": "completed",
            "plan_sha256": paid.target_sha256,
        }
        service.publish(r / f"workflows/{workflow}/state.json", state)
        service.close(r, paid, outcome="succeeded", result_sha256=stable_json_digest(state))
    service.publish(r / "analysis/modeling_plan.json", {"synthetic": "retained metadata"})
    service.publish(
        r / f"workflows/{workflow}/qa_report.json",
        {"synthetic": "actual native report placeholder"},
    )
    report = service.artifact(r, r / f"workflows/{workflow}/qa_report.json")
    service.publish(
        r / f"workflows/{workflow}/attempts/qa/succeeded.json",
        {
            "workflow_id": workflow,
            "status": "succeeded",
            "plan_sha256": paid.target_sha256,
            "outputs": [report.model_dump()],
        },
    )
    service.publish(
        r / f"workflows/{workflow}/qa_review.json", {"synthetic": "native review placeholder"}
    )
    review = service.artifact(r, r / f"workflows/{workflow}/qa_review.json")
    state_ref = service.artifact(r, r / f"workflows/{workflow}/state.json")
    from codex_blender_modeler.authoring_policy import diagnostics

    monkeypatch.setattr(
        diagnostics,
        "validate_qa_review",
        lambda *args, **kwargs: NS(
            scene_sha256=f.model.baseline_scene.sha256,
            qa_report=report,
            findings=[NS(kind="local_material", regression=True, improved=False)],
        ),
    )
    monkeypatch.setattr(e.api, "_scene", lambda *args, **kwargs: None)
    history = make_epoch_history(e.repo, r)
    activation = service.artifact(r, r / e.api.epoch_paths(f.model)[1])
    closure = DetailEpochParentOutcomeV04(
        parent_proposal=published,
        parent_activation=activation,
        ledger_sequence=history.ledger_sequence,
        ledger_head_sha256=history.ledger_head_sha256,
        reserved_usage=history.reserved_usage,
        findings=[review, state_ref],
    )
    service.publish(r / "finish/closure.json", closure)
    validation = SupplementSourceValidationV01(
        source_before=service.source_digest(),
        source_after=service.source_digest(),
        passed=True,
        evidence=[review],
    )
    service.publish(r / "finish/source.json", validation)
    data = f.model.model_dump(mode="json")
    for field in ("failed_workflow_state", "failed_attempt", "corrected_candidate"):
        data.pop(field)
    data.update(
        schema_version="0.4.0",
        epoch_id="material-finish",
        epoch_sequence=3,
        parent_proposal=published.model_dump(),
        parent_activation=activation.model_dump(),
        parent_outcome=service.artifact(r, r / "finish/closure.json").model_dump(),
        history=history.model_dump(),
        source_before=service.source_digest(),
        source_validation=service.artifact(r, r / "finish/source.json").model_dump(),
        findings=[review.model_dump(), state_ref.model_dump()],
        limits=MaterialFinishLimitsV01().model_dump(),
        appearance_metadata_append=None,
        retained_modeling_plan=service.artifact(r, r / "analysis/modeling_plan.json").model_dump(),
        basis_review=review.model_dump(),
        parent_material_workflow_state=state_ref.model_dump(),
    )
    return NS(e=e, model=StandardMaterialEpochProposalV04.model_validate(data))


def test_material_only_epoch_six_calls_no_uv_or_refund(material_epoch):
    """One correction and final QA add exactly six calls while retaining every prior failure."""
    c = material_epoch
    e = c.e
    r = e.root
    result = validate_detail_epoch_proposal(e.repo, r, c.model)
    assert result["new_epoch_reserve"]["native_calls"] == 6
    before = c.model.history.reserved_usage["native_calls"]
    service.publish(r / "finish/proposal.json", c.model)
    artifact = service.artifact(r, r / "finish/proposal.json")
    tools = (
        "build_scene",
        "inspect_scene",
        "inspect_materials",
        "render_material_swatches",
        "run_visual_qa",
        "promote_material_contracts",
    )
    for owner, role, action, cost in [
        (
            "finish-material",
            "material",
            "revise_local_material",
            AuthoringCostV01(
                build=1, inventory=2, qa_sets=1, qa_evaluations=1, promotion=1, native_calls=5
            ),
        ),
        (
            "finish-qa",
            "final_qa",
            "qa",
            AuthoringCostV01(qa_sets=1, qa_evaluations=1, native_calls=1),
        ),
    ]:
        target = plan(
            r,
            owner,
            intent="material_authoring" if role == "material" else "visual_qa",
            tools=tools if role == "material" else ("run_visual_qa",),
        )
        with e.api.detail_epoch_context(r, artifact, workflow_id=owner, role=role):
            e.api.activate(r)
            service.reserve(
                r,
                operation_id=owner,
                action=action,
                target_sha256=target,
                current_source_sha256=c.model.baseline_scene.sha256,
                reason="synthetic finite finish",
                cost=cost,
            )
            used = service.usage(service.decisions(r, service.load_mandate(r)))
    snapshot = r / e.api.epoch_paths(c.model)[2]
    assert all(p.is_file() and p.suffix == ".blob" for p in snapshot.iterdir())
    assert {p.stem for p in snapshot.iterdir()} == {
        item.sha256 for item in c.model.history.files.values()
    }
    assert max(len(str(p)) for p in snapshot.iterdir()) < 260
    assert used["native_calls"] == before + 6
    assert used["uv_authoring"] == c.model.history.reserved_usage["uv_authoring"]
    with e.api.detail_epoch_context(r, artifact, workflow_id="forbidden-uv", role="uv_only"):
        with pytest.raises(service.AuthoringBoundaryError, match="excludes UV"):
            e.api.require_operation(r, "forbidden-uv", "uv_only")
    assert make_epoch_history(e.repo, r).reserved_usage["native_calls"] == before + 6


def test_material_finish_limits_cannot_buy_geometry_or_extra_native():
    """The distinct contract cannot impersonate a UV retry or larger material budget."""
    from pydantic import ValidationError

    with pytest.raises(ValidationError):
        MaterialFinishLimitsV01(uv_authoring=1)
    with pytest.raises(ValidationError):
        MaterialFinishLimitsV01(local_material=2)
    with pytest.raises(ValidationError):
        MaterialFinishLimitsV01(resources=AuthoringCostV01(native_calls=7))


def test_material_epoch_requires_actual_regression(material_epoch, monkeypatch):
    """A successful appearance finding cannot be relabeled as another correction allowance."""
    from codex_blender_modeler.authoring_policy import diagnostics

    c = material_epoch
    monkeypatch.setattr(
        diagnostics,
        "validate_qa_review",
        lambda *a, **kw: NS(
            scene_sha256=c.model.baseline_scene.sha256,
            findings=[NS(kind="local_material", regression=False, improved=True)],
        ),
    )
    with pytest.raises(ValueError, match="lacks current-scene material regression"):
        validate_detail_epoch_proposal(c.e.repo, c.e.root, c.model)


def test_material_epoch_retains_exact_modeling_metadata(material_epoch):
    """The new material authority cannot rewrite previously applied metadata."""
    c = material_epoch
    changed = c.model.model_copy(
        update={
            "retained_modeling_plan": c.model.retained_modeling_plan.model_copy(
                update={"sha256": "e" * 64}
            )
        }
    )
    with pytest.raises(service.AuthoringBoundaryError):
        validate_detail_epoch_proposal(c.e.repo, c.e.root, changed)
