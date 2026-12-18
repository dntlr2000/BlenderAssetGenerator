"""Synthetic failed-UV successors preserve every charged prior reservation."""

from types import SimpleNamespace

import pytest
from test_authoring_continuation import scope  # noqa:F401
from test_authoring_continuation_boundary import continuation_job  # noqa:F401
from test_authoring_source_transition import plan, repaired  # noqa:F401
from test_detail_epoch import epoch_runtime, predecessor  # noqa:F401
from test_standard_supplement import proposal, runtime  # noqa:F401

from codex_blender_modeler.authoring_policy import service
from codex_blender_modeler.authoring_policy.detail_epoch import (
    DetailEpochParentOutcomeV03,
    StandardDetailEpochProposalV03,
    parse_detail_epoch,
    validate_detail_epoch_proposal,
)
from codex_blender_modeler.authoring_policy.epoch_history import make_epoch_history
from codex_blender_modeler.authoring_policy.models import AuthoringCostV01
from codex_blender_modeler.authoring_policy.supplement import SupplementSourceValidationV01


@pytest.fixture
def failed_parent(epoch_runtime):  # noqa:F811
    """Close a simulated native failed attempt honestly; no Blender is executed."""
    e = epoch_runtime
    w = "failed-uv"
    target = plan(
        e.root,
        w,
        intent="revise_asset",
        tools=("evaluate_candidate_revision", "promote_candidate_revision"),
    )
    directory = e.root / "workflows" / w
    service.publish(directory / "artifacts/r/revision_plan.json", {"synthetic": "old candidate"})
    with e.api.detail_epoch_context(e.root, e.artifact, workflow_id=w, role="uv_only"):
        e.api.activate(e.root)
        decision = service.reserve(
            e.root,
            operation_id=w,
            action="author_uv",
            target_sha256=target,
            current_source_sha256=e.model.baseline_scene.sha256,
            reason="synthetic failed UV",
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
        dp = e.root / f"authoring_policy/decisions/{decision.sequence:04d}.json"
        service.publish(
            directory / "authoring_binding.json",
            {
                "reservation": dp.relative_to(e.root).as_posix(),
                "reservation_sha256": service.sha256_file(dp),
            },
        )
        attempt = {
            "workflow_id": w,
            "job_id": e.root.name,
            "status": "failed",
            "step_id": "revision.evaluate",
            "plan_sha256": target,
            "reason_code": "host_failure",
            "error_type": "BlenderRunError",
            "error_message": "synthetic smoothing conflict",
            "completed_at": service.now(),
        }
        service.publish(directory / "attempts/revision.evaluate/failed.json", attempt)
        service.publish(
            directory / "state.json",
            {"workflow_id": w, "job_id": e.root.name, "status": "failed", "plan_sha256": target},
        )
        failure = service.artifact(e.root, directory / "attempts/revision.evaluate/failed.json")
        service.close(e.root, decision, outcome="failed", result_sha256=failure.sha256)
    history = make_epoch_history(e.repo, e.root)
    parent = service.artifact(e.root, e.root / e.api.epoch_paths(e.model)[0])
    activation = service.artifact(e.root, e.root / e.api.epoch_paths(e.model)[1])
    state = service.artifact(e.root, directory / "state.json")
    outcome = DetailEpochParentOutcomeV03(
        parent_proposal=parent,
        parent_activation=activation,
        ledger_sequence=history.ledger_sequence,
        ledger_head_sha256=history.ledger_head_sha256,
        reserved_usage=history.reserved_usage,
        findings=[state, failure],
    )
    service.publish(e.root / "next/closure.json", outcome)
    service.publish(e.root / "next/corrected.json", {"synthetic": "corrected candidate"})
    proof = SupplementSourceValidationV01(
        source_before=e.model.proposed_source_sha256,
        source_after=service.source_digest(),
        passed=True,
        evidence=[failure],
    )
    service.publish(e.root / "next/source.json", proof)
    data = e.model.model_dump(mode="json")
    data.update(
        schema_version="0.3.0",
        epoch_id="uv-second",
        epoch_sequence=2,
        parent_proposal=parent.model_dump(),
        parent_activation=activation.model_dump(),
        parent_outcome=service.artifact(e.root, e.root / "next/closure.json").model_dump(),
        source_before=e.model.proposed_source_sha256,
        source_validation=service.artifact(e.root, e.root / "next/source.json").model_dump(),
        history=history.model_dump(),
        findings=[*data["findings"], state.model_dump(), failure.model_dump()],
        failed_workflow_state=state.model_dump(),
        failed_attempt=failure.model_dump(),
        corrected_candidate=service.artifact(e.root, e.root / "next/corrected.json").model_dump(),
    )
    model = StandardDetailEpochProposalV03.model_validate(data)
    return SimpleNamespace(e=e, model=model)


def test_failed_parent_new_version_and_cumulative_scope(failed_parent):
    """A new explicit contract preserves native16 failure and old activation bytes."""
    c = failed_parent
    e = c.e
    assert parse_detail_epoch(c.model.model_dump_json()) == c.model
    result = validate_detail_epoch_proposal(e.repo, e.root, c.model)
    assert result["cumulative_reserved_usage"]["native_calls"] == 67
    assert result["new_epoch_reserve"]["native_calls"] == 27
    assert result["executable"] is False


@pytest.mark.parametrize("field,value", [("epoch_sequence", 4), ("source_before", "d" * 64)])
def test_failed_successor_rejects_changed_parent(failed_parent, field, value):
    """Explicit successor cannot skip ancestry or change predecessor source."""
    c = failed_parent
    with pytest.raises(ValueError):
        validate_detail_epoch_proposal(
            c.e.repo, c.e.root, c.model.model_copy(update={field: value})
        )


def test_successor_activation_and_new_paid_uv_keep_failed_parent(failed_parent):
    """Publish a separate child and reserve new work without altering or refunding its parent."""
    c = failed_parent
    e = c.e
    old = {p: p.read_bytes() for p in (e.root / "authoring_policy").rglob("*.json")}
    service.publish(e.root / "next/proposal.json", c.model)
    artifact = service.artifact(e.root, e.root / "next/proposal.json")
    target = plan(
        e.root,
        "second-uv",
        intent="revise_asset",
        tools=("evaluate_candidate_revision", "promote_candidate_revision"),
    )
    with e.api.detail_epoch_context(e.root, artifact, workflow_id="second-uv", role="uv_only"):
        published = e.api.activate(e.root)
        assert e.api.activate(e.root) == published
        decision = service.reserve(
            e.root,
            operation_id="second-uv",
            action="author_uv",
            target_sha256=target,
            current_source_sha256=c.model.baseline_scene.sha256,
            reason="synthetic second explicit UV",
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
        assert decision.epoch == published
        used = service.usage(service.decisions(e.root, service.load_mandate(e.root)))
        assert used["native_calls"] == 83
        assert used["uv_authoring"] == 2
    assert all(path.read_bytes() == raw for path, raw in old.items())
    cumulative = make_epoch_history(e.repo, e.root)
    assert cumulative.reserved_usage["native_calls"] == 83
    assert cumulative.reserved_usage["uv_authoring"] == 2


def test_successor_cannot_repeat_uncorrected_candidate(failed_parent):
    """A new allowance must bind a changed candidate rather than retry unchanged bad data."""
    c = failed_parent
    old = service.artifact(
        c.e.root, c.e.root / "workflows/failed-uv/artifacts/r/revision_plan.json"
    )
    with pytest.raises(ValueError, match="distinct corrected"):
        validate_detail_epoch_proposal(
            c.e.repo, c.e.root, c.model.model_copy(update={"corrected_candidate": old})
        )


def test_successor_cannot_drop_failure_from_reason(failed_parent):
    """Source repair and prior review alone are not evidence of this new failure scope."""
    c = failed_parent
    with pytest.raises(ValueError, match="retain actual failed"):
        validate_detail_epoch_proposal(
            c.e.repo, c.e.root, c.model.model_copy(update={"findings": c.e.model.findings})
        )


def test_successor_cannot_expand_targets(failed_parent):
    """A failure does not grant new object/material or geometry scope."""
    c = failed_parent
    expanded_scope = c.model.scope.model_copy(
        update={"uv_targets": [*c.model.scope.uv_targets, "extra"]}
    )
    with pytest.raises(ValueError, match="expands or changes"):
        validate_detail_epoch_proposal(
            c.e.repo, c.e.root, c.model.model_copy(update={"scope": expanded_scope})
        )
