"""Reject forged pre-swatch checkpoint variants without native execution or source mutation."""

from types import SimpleNamespace as NS

import pytest
from pydantic import ValidationError

from codex_blender_modeler.authoring_policy import service
from codex_blender_modeler.authoring_policy.material_source_repair import (
    MaterialSourceRepairV02,
    _checkpoint_steps,
    parse_material_source_repair,
)

ERROR = "AuthoringBoundaryError: stale authoring evidence: reports/material_validation.json"
DONE = {
    "geometry.prerequisite",
    "material.uv_inventory",
    "material.scaffold",
    "material.author",
    "material.promote",
    "material.contract_validate",
    "material.fidelity",
    "material.build",
    "material.inspect",
}


def fixture():
    """Construct minimal explicit blocked-state shape, not a real artifact or approval."""
    steps = [
        NS(step_id=k, status="complete", attempt_count=1, completion_fingerprint="a" * 64)
        for k in sorted(DONE)
    ]
    steps += [
        NS(
            step_id=k,
            status="blocked" if k == "material.swatches" else "pending",
            attempt_count=0,
            completion_fingerprint=None,
            started_at=None,
            completed_at=None,
            reason_code="host_failure" if k == "material.swatches" else None,
            error=ERROR if k == "material.swatches" else None,
            artifacts=[NS(sha256=None)],
        )
        for k in [
            "material.swatches",
            "material.report",
            "material.approval",
            "qa.run",
            "qa.report",
            "qa.visual_reading",
            "qa.review",
        ]
    ]
    item = NS(schema_version="0.2.0", blocked_error=ERROR)
    state = NS(
        status="blocked",
        reason_code="host_failure",
        current_step_id="material.swatches",
        waiting_gate=None,
        steps=steps,
    )
    return item, state


def test_exact_pre_swatch_checkpoint():
    """Only successful prior steps and zero attempted swatches enter this new version."""
    item, state = fixture()
    assert _checkpoint_steps(item, state) == DONE


@pytest.mark.parametrize(
    "field,value",
    [
        ("status", "running"),
        ("status", "waiting_for_approval"),
        ("current_step_id", "material.approval"),
        ("waiting_gate", "material_swatches"),
        ("reason_code", "user_cancelled"),
    ],
)
def test_state_mutations_rejected(field, value):
    """Never relabel another gate, cancellation or running state as this blocked checkpoint."""
    item, state = fixture()
    setattr(state, field, value)
    with pytest.raises(service.AuthoringBoundaryError):
        _checkpoint_steps(item, state)


@pytest.mark.parametrize(
    "field,value",
    [
        ("attempt_count", 1),
        ("status", "failed"),
        ("completion_fingerprint", "a" * 64),
        ("started_at", "2026-11-09T00:00:00Z"),
        ("completed_at", "2026-11-09T00:00:00Z"),
        ("error", "Permission denied"),
        ("reason_code", "cancelled"),
        ("artifacts", [NS(sha256="a" * 64)]),
    ],
)
def test_swatch_mutations_rejected(field, value):
    """An attempted, cancelled, differently failed or produced swatch needs other authority."""
    item, state = fixture()
    step = next(s for s in state.steps if s.step_id == "material.swatches")
    setattr(step, field, value)
    with pytest.raises(service.AuthoringBoundaryError):
        _checkpoint_steps(item, state)


@pytest.mark.parametrize("target", ["material.build", "material.inspect", "material.promote"])
def test_prior_native_must_complete(target):
    """Partial native work cannot masquerade as successful exact host checkpoint."""
    item, state = fixture()
    next(s for s in state.steps if s.step_id == target).status = "failed"
    with pytest.raises(service.AuthoringBoundaryError):
        _checkpoint_steps(item, state)


@pytest.mark.parametrize("target", ["material.report", "qa.run", "qa.review"])
def test_future_attempt_forbidden(target):
    """Unexecuted remainder is not replay authority for an already tried later operation."""
    item, state = fixture()
    next(s for s in state.steps if s.step_id == target).attempt_count = 1
    with pytest.raises(service.AuthoringBoundaryError):
        _checkpoint_steps(item, state)


def test_v01_cannot_accept_v02_block():
    """Legacy version never acquires pre-swatch semantics by inference."""
    item, state = fixture()
    item.schema_version = "0.1.0"
    with pytest.raises(service.AuthoringBoundaryError):
        _checkpoint_steps(item, state)


@pytest.mark.parametrize("version", ["0.0.0", "0.3.0", None])
def test_unknown_version_rejected(version):
    """Dispatch refuses unsupported or missing versions, with no migration."""
    with pytest.raises(service.AuthoringBoundaryError):
        parse_material_source_repair({"schema_version": version})


@pytest.mark.parametrize(
    "field,value",
    [
        ("additional_budget", 1),
        ("native_executed", True),
        ("human_approval", True),
        ("checkpoint", "material.approval"),
        ("blocked_error", "other"),
    ],
)
def test_strict_v02_disallows_new_authority(field, value):
    """Native execution, new resources and human approval cannot be serialized by this model."""
    # Missing required fields are irrelevant: validate the exact constrained field in isolation.
    from pydantic import TypeAdapter

    with pytest.raises(ValidationError):
        TypeAdapter(MaterialSourceRepairV02.model_fields[field].annotation).validate_python(value)


def test_v01_waiting_gate_still_supported():
    """Keep the original completed-swatches checkpoint meaning unchanged."""
    item, state = fixture()
    item.schema_version = "0.1.0"
    state.status = "waiting_for_approval"
    state.current_step_id = "material.approval"
    state.waiting_gate = "material_swatches"
    for step in state.steps:
        if step.step_id in {"material.swatches", "material.report"}:
            step.status = "complete"
        elif step.step_id == "material.approval":
            step.status = "waiting_for_approval"
    assert _checkpoint_steps(item, state) == DONE | {"material.swatches", "material.report"}
