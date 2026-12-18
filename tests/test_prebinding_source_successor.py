"""Synthetic boundary checks; actual admission is separately proven against copied job bytes."""

import json
from types import SimpleNamespace as NS

import pytest
from test_qa_strategy_correction import case  # noqa: F401

from codex_blender_modeler.authoring_policy import prebinding_source_successor as p
from codex_blender_modeler.authoring_policy import service


@pytest.fixture
def successor(case, monkeypatch):  # noqa: F811
    """Reuse full historical correction evidence while isolating the tested predecessor reader."""
    from codex_blender_modeler.authoring_policy import (
        detail_epoch,
        detail_epoch_runtime,
        epoch_history,
    )
    from codex_blender_modeler.authoring_policy import (
        postpromotion_reconciliation as old,
    )
    from codex_blender_modeler.authoring_policy.qa_strategy_correction import correction_path
    from codex_blender_modeler.orchestration.models import WorkflowPlan, WorkflowRequest

    root, correction, _, put = case
    epoch = "test"
    workflow = "wf-20261110t110539z-8b58112c"
    prefix = f"workflows/{workflow}"
    proposal = put(f"authoring_policy/detail_epochs/{epoch}/proposal.json", {})
    activation = put(f"authoring_policy/detail_epochs/{epoch}/activation.json", {})
    canonical = put("analysis/scene_spec.json", {})
    modeling = put("analysis/modeling_plan.json", {})
    reference = put("input/reference.png", {})
    model = NS(
        epoch_id=epoch,
        job_id=root.name,
        schema_version="0.5.0",
        reference=reference,
        basis_review=correction.review,
        parent_material_workflow_state=correction.state,
        history=NS(
            files={r.path: r for r in (correction.decision, correction.result, correction.state)}
        ),
    )
    monkeypatch.setattr(detail_epoch, "parse_detail_epoch", lambda _: model)
    monkeypatch.setattr(detail_epoch_runtime, "_activation", lambda *a: None)
    monkeypatch.setattr(detail_epoch_runtime, "_snapshot_history", lambda *a: None)
    monkeypatch.setattr(epoch_history, "validate_epoch_history", lambda *a: None)
    monkeypatch.setattr(old, "validate_postpromotion_amendment", lambda *a, **kw: "b" * 64)
    monkeypatch.setattr(service, "parse_decision", lambda _: NS(operation_id="old"))
    monkeypatch.setattr(service, "source_digest", lambda: "c" * 64)
    for number in range(1, 46):
        put(f"authoring_policy/decisions/{number:04d}.json", {})
    ledger = {
        correction.decision.path: correction.decision,
        correction.result.path: correction.result,
    }
    terminal = old.SuccessPromotionSourceAmendmentV01(
        proposal=proposal,
        activation=activation,
        source_before="a" * 64,
        source_after="b" * 64,
        source_validation=correction.source_validation,
        workflow_id="old",
        trial_id="trial",
        ledger_sequence=46,
        ledger=ledger,
        proof={"scene_after": canonical, "model_after": modeling},
        reason="fixture",
        recorded_at="2026-11-10T00:00:00+00:00",
    )
    terminal_ref = put(old.success_amendment_path(model), terminal.model_dump(mode="json"))
    intent_data = json.loads((root / correction.intent.path).read_bytes())
    intent_data["baseline_scene"] = canonical.model_dump()
    intent = put(f"{prefix}/inputs/authoring_revision_intent.json", intent_data)
    epoch_ref = put(f"{prefix}/inputs/authoring_detail_epoch.json", {})
    routing = put(
        f"{prefix}/routing.json",
        dict(
            workflow_id=workflow,
            job_id=root.name,
            intent="material_authoring",
            execution_policy="standard",
            delivery_scope="preview_only",
        ),
    )
    request = WorkflowRequest(
        workflow_id=workflow,
        job_id=root.name,
        raw_request="Material fixture",
        intent_hint="material_authoring",
        requested_scope="material_only",
        delivery_scope="preview_only",
        primary_reference={"kind": "reference", **reference.model_dump()},
        authoring_revision_intent={"kind": "authoring_revision_intent", **intent.model_dump()},
        authoring_detail_epoch={"kind": "authoring_detail_epoch", **epoch_ref.model_dump()},
        created_at="2026-11-10T00:00:00+00:00",
    )
    request_ref = put(f"{prefix}/request.json", request.model_dump(mode="json"))
    plan = WorkflowPlan(
        workflow_id=workflow,
        job_id=root.name,
        request_sha256=request_ref.sha256,
        routing_sha256=routing.sha256,
        intent="material_authoring",
        scope="material_only",
        delivery_scope="preview_only",
        destination=dict(requested={}, status="not_requested", reason="fixture"),
        steps=[
            dict(
                step_id="material.author", title="Author", phase="material", execution_mode="agent"
            )
        ],
        terminal_step_id="material.author",
        created_at="2026-11-10T00:00:00+00:00",
    )
    plan_ref = put(f"{prefix}/plan.json", plan.model_dump(mode="json"))
    test_log = put("tests.log", {})
    tested = put(
        "tested.json",
        dict(
            source_before="b" * 64,
            source_after="c" * 64,
            passed=True,
            evidence=[test_log.model_dump()],
        ),
    )
    corr = put(correction_path(correction.workflow_id), correction.model_dump(mode="json"))
    item = p.PrebindingSourceSuccessorV01(
        job_id=root.name,
        proposal=proposal,
        activation=activation,
        successful_amendment=terminal_ref,
        workflow_id=workflow,
        source_before="b" * 64,
        source_after="c" * 64,
        source_validation=tested,
        ledger_sequence=46,
        ledger=ledger,
        partial_files={r.path: r for r in (request_ref, plan_ref, routing, intent, epoch_ref)},
        canonical_scene=canonical,
        canonical_model=modeling,
        qa_correction=corr,
        qa_source_validation=correction.source_validation,
        reason="fixture",
        recorded_at="2026-11-10T00:00:00+00:00",
    )
    return root, model, item, put


def test_admission_is_create_once_and_zero_budget(successor):
    """An exact retry preserves all prefix bytes and never creates a reservation or state."""
    root, model, item, _ = successor
    before = {str(x): x.read_bytes() for x in (root / "authoring_policy/decisions").glob("*")}
    first = p.append_prebinding_source_successor(root, model, item)
    assert p.append_prebinding_source_successor(root, model, item) == first
    assert before == {
        str(x): x.read_bytes() for x in (root / "authoring_policy/decisions").glob("*")
    }
    assert not (root / f"workflows/{item.workflow_id}/state.json").exists()
    assert p.validate_successor(root, model, item) == item.source_after


@pytest.mark.parametrize(
    "name",
    [
        "state.json",
        "authoring_binding.json",
        "attempts/x.json",
        "completions/x.json",
        "authoring_gates/x.json",
        "unknown.txt",
    ],
)
def test_started_or_extended_workflow_rejected(successor, name):
    """No paid, executed or unknown state can masquerade as the original partial plan."""
    root, model, item, put = successor
    put(f"workflows/{item.workflow_id}/{name}", {})
    with pytest.raises(service.AuthoringBoundaryError, match="additional artifacts"):
        p.append_prebinding_source_successor(root, model, item)


@pytest.mark.parametrize(
    "field,value",
    [
        ("job_id", "other"),
        ("source_before", "d" * 64),
        ("source_after", "d" * 64),
        ("ledger_sequence", 47),
        ("workflow_id", "other"),
        ("partial_files", {}),
    ],
)
def test_changed_identity_or_source_rejected(successor, field, value):
    """Neither rehashed source claims nor scope/prefix changes grant succession."""
    root, model, item, _ = successor
    with pytest.raises((service.AuthoringBoundaryError, ValueError)):
        p.append_prebinding_source_successor(root, model, item.model_copy(update={field: value}))


@pytest.mark.parametrize(
    "field",
    [
        "qa_correction",
        "qa_source_validation",
        "source_validation",
        "successful_amendment",
        "canonical_scene",
    ],
)
def test_bound_dependency_tamper_rejected(successor, field):
    """Every bound predecessor, QA and canonical dependency is hash checked."""
    root, model, item, _ = successor
    (root / getattr(item, field).path).write_bytes(b"changed")
    with pytest.raises((service.AuthoringBoundaryError, ValueError)):
        p.append_prebinding_source_successor(root, model, item)


def test_new_reservation_and_runtime_drift_rejected(successor, monkeypatch):
    """An advanced prefix or different live runtime cannot enter a tested checkpoint."""
    root, model, item, put = successor
    monkeypatch.setattr(service, "source_digest", lambda: "d" * 64)
    with pytest.raises(service.AuthoringBoundaryError, match="runtime"):
        p.append_prebinding_source_successor(root, model, item)
    put("authoring_policy/decisions/0047.json", {})
    with pytest.raises(service.AuthoringBoundaryError, match="advanced"):
        p.append_prebinding_source_successor(root, model, item)


@pytest.mark.parametrize(
    "field,value",
    [
        ("added_native_allowance", 1),
        ("added_role_allowance", 1),
        ("human_approval", True),
        ("native_execution", True),
    ],
)
def test_schema_forbids_widening(successor, field, value):
    """Source repair is never new scope, native execution or human acceptance."""
    _, _, item, _ = successor
    with pytest.raises(ValueError):
        p.PrebindingSourceSuccessorV01.model_validate(item.model_dump() | {field: value})


def test_archive_mutation_rejected_on_retry(successor):
    """An uncertain publication retry still rechecks content-addressed checkpoint bytes."""
    root, model, item, _ = successor
    p.append_prebinding_source_successor(root, model, item)
    path = root / f"{p.archive_base(model)}/{item.canonical_scene.sha256}.blob"
    path.write_bytes(b"tampered")
    with pytest.raises(service.AuthoringBoundaryError):
        p.append_prebinding_source_successor(root, model, item)


def test_schema_matches_generated_projection():
    """The checked-in schema remains the strict model's exact projection."""
    from pathlib import Path

    path = (
        Path(__file__).resolve().parents[1] / "schemas/prebinding_source_successor_v01.schema.json"
    )
    assert json.loads(path.read_bytes()) == p.PrebindingSourceSuccessorV01.model_json_schema()


@pytest.mark.parametrize("after_publish", [False, True])
def test_interrupted_publication_retries_without_new_authority(
    successor, monkeypatch, after_publish
):
    """Exact retries recover partial archives or a lost publication response without new work."""
    root, model, item, _ = successor
    original = service.publish

    def interrupted(path, payload):
        """Inject uncertainty immediately before or after the final create-once publication."""
        if after_publish:
            original(path, payload)
        raise RuntimeError("injected publication interruption")

    monkeypatch.setattr(service, "publish", interrupted)
    with pytest.raises(RuntimeError, match="interruption"):
        p.append_prebinding_source_successor(root, model, item)
    monkeypatch.setattr(service, "publish", original)
    result = p.append_prebinding_source_successor(root, model, item)
    assert result == service.artifact(root, root / p.successor_path(model))
    assert len(list((root / "authoring_policy/decisions").glob("*.json"))) == 46
    assert not (root / f"workflows/{item.workflow_id}/state.json").exists()


def test_changed_retry_payload_rejected(successor):
    """A published companion cannot be replaced even by an otherwise plausible correction."""
    root, model, item, _ = successor
    before = p.append_prebinding_source_successor(root, model, item)
    with pytest.raises(service.AuthoringBoundaryError, match="different"):
        p.append_prebinding_source_successor(
            root, model, item.model_copy(update={"reason": "changed"})
        )
    assert service.artifact(root, root / p.successor_path(model)) == before
