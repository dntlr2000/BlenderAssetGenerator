"""V04 mechanics with synthetic native-stage proof; actual native evidence has separate probes."""

from datetime import UTC, datetime
from types import SimpleNamespace as NS

import pytest
from test_detail_epoch_prenative_repair import checkpoint, pair, prefix, proof  # noqa:F401

from codex_blender_modeler.authoring_policy import detail_epoch_native_checkpoint as module
from codex_blender_modeler.authoring_policy import detail_epoch_prenative_repair as prior
from codex_blender_modeler.authoring_policy import service
from codex_blender_modeler.authoring_policy.detail_epoch_runtime import (
    AuthoringTopologyRecoveryDecisionV07,
)
from codex_blender_modeler.authoring_policy.models import AuthoringCostV01
from codex_blender_modeler.authoring_policy.supplement import SupplementSourceValidationV01

REAL_PARSE = service.parse_decision


@pytest.fixture
def post(checkpoint, monkeypatch):  # noqa:F811
    """Keep real publication mechanics; explicitly substitute native stage semantics."""
    c = checkpoint
    r = c.p.root
    prior.append_pre_native_source_repair(r, c.model, c.repair)
    proofref = service.artifact(
        r,
        c.p.write(
            "tested_post_source.json",
            SupplementSourceValidationV01(
                source_before="b" * 64,
                source_after="c" * 64,
                passed=True,
                evidence=[c.repair.source_validation],
            ),
        ),
    )
    repair = module.DetailEpochSourceRepairV04(
        proposal=c.repair.proposal,
        activation=c.repair.activation,
        prior_source_repair=service.artifact(r, r / prior.pre_native_path(c.model)),
        source_before="b" * 64,
        source_after="c" * 64,
        source_validation=proofref,
        history=c.repair.history,
        canonical_scene=c.repair.canonical_scene,
        workflow_id=c.p.wf,
        trial_id=c.p.trialid,
        stage_proof=c.repair.pre_native_proof,
        reason="Synthetic native proof wiring test only",
        recorded_at=datetime.now(UTC).isoformat(),
    )
    from codex_blender_modeler.auto_revision import native_stage_recovery as native

    monkeypatch.setattr(native, "validate_recorded_native_stage_checkpoint", lambda *a, **kw: None)
    monkeypatch.setattr(
        native,
        "validate_native_stage_checkpoint",
        lambda *a, **kw: {k: v.model_dump() for k, v in repair.stage_proof.items()},
    )
    c.p.policy.cost = AuthoringCostV01(native_calls=16)
    monkeypatch.setattr(module, "validate_epoch_history", lambda *a: [c.p.policy])
    monkeypatch.setattr(service, "source_digest", lambda: "c" * 64)
    return NS(c=c, r=r, repair=repair)


def test_post_checkpoint_append_keeps_old_source_and_usage(post):
    """No old reservation is rewritten, refunded or moved to the repaired source."""
    p = post
    old = {f: service.sha256_file(f) for f in p.r.rglob("*") if f.is_file()}
    ref = module.append_native_stage_source_repair(p.r, p.c.model, p.repair)
    assert old == {f: service.sha256_file(f) for f in old}
    assert ref == module.append_native_stage_source_repair(p.r, p.c.model, p.repair)
    from codex_blender_modeler.authoring_policy.detail_epoch_source_repair import (
        decision_source,
        effective_source,
    )

    assert decision_source(p.r, p.c.model, 30) == "a" * 64
    assert decision_source(p.r, p.c.model, 31) == "c" * 64
    assert effective_source(p.r, p.c.model) == "c" * 64
    assert p.repair.history.reserved_usage["native_calls"] == 136


@pytest.mark.parametrize(
    "key,value",
    [("added_native_allowance", 2), ("added_role_allowance", 1), ("completed_native_stages", 0)],
)
def test_post_checkpoint_is_finite(post, key, value):
    """Unbounded budgets or reclassified stage counts are not representable."""
    raw = post.repair.model_dump()
    raw[key] = value
    with pytest.raises(ValueError):
        module.DetailEpochSourceRepairV04.model_validate(raw)


def test_topology_decision_exact_cost_and_checkpoint(post):
    """Only one exact inspection record is recognized; prior decisions retain their versions."""
    p = post
    ref = module.append_native_stage_source_repair(p.r, p.c.model, p.repair)
    item = AuthoringTopologyRecoveryDecisionV07(
        job_id=p.r.name,
        mandate_sha256="a" * 64,
        source_sha256="c" * 64,
        sequence=31,
        previous_sha256=p.repair.history.ledger_head_sha256,
        operation_id=p.c.p.wf + ".topology_reinspection",
        action="inspect_topology_recovery",
        target_sha256=ref.sha256,
        current_source_sha256=p.repair.canonical_scene.sha256,
        reason="Exact one extra inspection",
        cost=AuthoringCostV01(inventory=1, native_calls=1),
        created_at=datetime.now(UTC).isoformat(),
        epoch=p.repair.proposal,
        native_stage_repair=ref,
    )
    module.validate_topology_decision(p.r, p.c.model, item)
    assert REAL_PARSE(item.model_dump_json().encode()) == item
    for updates in (
        {"cost": AuthoringCostV01(native_calls=2)},
        {"sequence": 32},
        {"target_sha256": "f" * 64},
    ):
        with pytest.raises(service.AuthoringBoundaryError):
            module.validate_topology_decision(p.r, p.c.model, item.model_copy(update=updates))
