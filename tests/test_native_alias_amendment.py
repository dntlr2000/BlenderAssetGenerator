"""Source-only amendment mechanics and staged/canonical V07 boundary regressions."""

from datetime import UTC, datetime
from types import SimpleNamespace as NS

import pytest
from test_detail_epoch_native_checkpoint import checkpoint, pair, post, prefix, proof  # noqa:F401

from codex_blender_modeler.authoring_policy import detail_epoch_native_amendment as module
from codex_blender_modeler.authoring_policy import detail_epoch_native_checkpoint as native
from codex_blender_modeler.authoring_policy import detail_epoch_runtime as runtime
from codex_blender_modeler.authoring_policy import service
from codex_blender_modeler.authoring_policy.models import AuthoringCostV01
from codex_blender_modeler.authoring_policy.supplement import SupplementSourceValidationV01


@pytest.fixture
def amendment(post, monkeypatch):  # noqa:F811
    """Mock only the native failure semantics in this synthetic policy fixture."""
    p = post
    cp = native.append_native_stage_source_repair(p.r, p.c.model, p.repair)
    validation = p.c.p.write(
        "alias_source_test.json",
        SupplementSourceValidationV01(
            source_before="c" * 64, source_after="d" * 64, passed=True, evidence=[cp]
        ),
    )
    value = module.NativeAliasSourceAmendmentV01(
        native_checkpoint=cp,
        proposal=p.repair.proposal,
        source_before="c" * 64,
        source_after="d" * 64,
        source_validation=service.artifact(p.r, validation),
        workflow_id=p.repair.workflow_id,
        trial_id=p.repair.trial_id,
        history=p.repair.history,
        alias_failure_proof=p.repair.stage_proof,
        reason="Explicit synthetic alias checkpoint",
        recorded_at=datetime.now(UTC).isoformat(),
    )
    from codex_blender_modeler.auto_revision import native_alias_recovery

    monkeypatch.setattr(
        native_alias_recovery, "validate_recorded_native_alias_failure", lambda *a, **kw: None
    )
    monkeypatch.setattr(
        native_alias_recovery,
        "validate_native_alias_failure",
        lambda *a, **kw: {k: v.model_dump() for k, v in value.alias_failure_proof.items()},
    )
    monkeypatch.setattr(module, "validate_epoch_history", lambda *a: [p.c.p.policy])
    monkeypatch.setattr(service, "source_digest", lambda: "d" * 64)
    return NS(p=p, value=value)


def test_amendment_preserves_paid_records_and_v04(amendment):
    """The old checkpoint and budgets stay immutable while only future source identity changes."""
    a = amendment
    p = a.p
    old = {f: service.sha256_file(f) for f in p.r.rglob("*") if f.is_file()}
    ref = module.append_native_alias_amendment(p.r, p.c.model, a.value)
    assert old == {f: service.sha256_file(f) for f in old}
    assert ref == module.append_native_alias_amendment(p.r, p.c.model, a.value)
    from codex_blender_modeler.authoring_policy.detail_epoch_source_repair import decision_source

    assert decision_source(p.r, p.c.model, 30) == "a" * 64
    assert decision_source(p.r, p.c.model, 31) == "d" * 64
    assert a.value.added_native_allowance == a.value.added_role_allowance == 0


@pytest.mark.parametrize("field", ["added_native_allowance", "added_role_allowance"])
def test_amendment_cannot_add_capacity(amendment, field):
    """Fixing a proposal identity does not grant another inspection or revision."""
    raw = amendment.value.model_dump()
    raw[field] = 1
    with pytest.raises(ValueError):
        module.NativeAliasSourceAmendmentV01.model_validate(raw)


def test_staged_context_decision_binds_canonical_epoch(post, monkeypatch):  # noqa:F811
    """V07 must match the canonical checkpoint even when the public request uses a staged alias."""
    p = post
    native.append_native_stage_source_repair(p.r, p.c.model, p.repair)
    staged = p.c.p.write("workflows/staged/inputs/epoch.json", {"synthetic": "ancestor proposal"})
    selected = service.artifact(p.r, staged)
    assert selected.sha256 == p.repair.proposal.sha256 and selected.path != p.repair.proposal.path
    current = NS(
        root=p.r,
        artifact=selected,
        model=p.c.model,
        workflow_id=p.c.p.wf,
        role="structural_detail",
        validated=True,
    )
    monkeypatch.setattr(runtime, "active_context", lambda *a: current)
    monkeypatch.setattr(runtime, "require_operation", lambda *a: None)
    monkeypatch.setattr(runtime, "_scene", lambda *a, **k: None)
    fields = runtime.decision_fields(
        p.r,
        operation_id=p.c.p.wf + ".topology_reinspection",
        action="inspect_topology_recovery",
        cost=AuthoringCostV01(inventory=1, native_calls=1),
        strategy_switch=False,
        items=[],
    )
    assert fields["epoch"] == p.repair.proposal
    assert fields["epoch"] != selected
