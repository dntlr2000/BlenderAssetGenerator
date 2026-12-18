"""Synthetic exact activation/source repair tests never run native Blender."""

from types import SimpleNamespace

import pytest
from test_authoring_continuation import scope  # noqa:F401
from test_authoring_continuation_boundary import continuation_job  # noqa:F401
from test_authoring_source_transition import plan, repaired  # noqa:F401
from test_detail_epoch import epoch_runtime, predecessor  # noqa:F401
from test_standard_supplement import proposal, runtime  # noqa:F401

from codex_blender_modeler.authoring_policy import service
from codex_blender_modeler.authoring_policy.detail_epoch_source_repair import (
    DetailEpochSourceRepairV01,
    append_source_repair,
    effective_source,
)
from codex_blender_modeler.authoring_policy.supplement import SupplementSourceValidationV01


@pytest.fixture
def repair_case(epoch_runtime, monkeypatch):  # noqa:F811
    """Activate old source first, then model a tested runtime-only repair without reservations."""
    e = epoch_runtime
    with e.api.detail_epoch_context(e.root, e.artifact):
        e.api.activate(e.root)
    before = {p: p.read_bytes() for p in (e.root / "authoring_policy").rglob("*.json")}
    proof = SupplementSourceValidationV01(
        source_before=e.model.proposed_source_sha256,
        source_after="a" * 64,
        passed=True,
        evidence=e.model.findings,
    )
    service.publish(e.root / "epoch_inputs/repair_tests.json", proof)
    proposal_path, receipt_path, _ = e.api.epoch_paths(e.model)
    repair = DetailEpochSourceRepairV01(
        proposal=service.artifact(e.root, e.root / proposal_path),
        activation=service.artifact(e.root, e.root / receipt_path),
        source_before=e.model.proposed_source_sha256,
        source_after="a" * 64,
        source_validation=service.artifact(e.root, e.root / "epoch_inputs/repair_tests.json"),
        ledger_sequence=e.history.ledger_sequence,
        ledger_head_sha256=e.history.ledger_head_sha256,
        reason="Exact validated intent routing bugfix",
        recorded_at=service.now(),
    )
    monkeypatch.setattr(service, "source_digest", lambda: "a" * 64)
    return SimpleNamespace(e=e, repair=repair, before=before)


def test_append_repair_preserves_all_old_bytes_and_active_scope(repair_case):
    """An explicit repair changes only the effective runtime, not quota or activation."""
    c = repair_case
    e = c.e
    a = append_source_repair(e.root, e.model, c.repair)
    assert append_source_repair(e.root, e.model, c.repair) == a
    assert effective_source(e.root, e.model) == "a" * 64
    with e.api.detail_epoch_context(e.root, e.artifact):
        assert service.load_mandate(e.root)
        assert (
            service.usage(service.decisions(e.root, service.load_mandate(e.root)))
            == e.history.reserved_usage
        )
    assert all(path.read_bytes() == raw for path, raw in c.before.items())


@pytest.mark.parametrize(
    "field,value",
    [
        ("ledger_head_sha256", "b" * 64),
        ("source_before", "d" * 64),
        ("source_after", "b" * 64),
        ("ledger_sequence", 999),
    ],
)
def test_repair_exact_negative_controls(repair_case, field, value):
    """Wrong source validation, predecessor or prefix never publishes authority."""
    c = repair_case
    with pytest.raises(service.AuthoringBoundaryError):
        append_source_repair(c.e.root, c.e.model, c.repair.model_copy(update={field: value}))


def test_repair_rejects_any_new_reservation(repair_case):
    """Even zero-native appended decisions disallow first-use source repair."""
    c = repair_case
    service.publish(c.e.root / "authoring_policy/decisions/9999.json", {"synthetic": "unexpected"})
    with pytest.raises(service.AuthoringBoundaryError, match="zero reservations"):
        append_source_repair(c.e.root, c.e.model, c.repair)


def test_repaired_source_reservation_charges_original_finite_epoch(repair_case):
    """New V05 records use repaired source while immutable epoch limits stay identical."""
    from codex_blender_modeler.authoring_policy.models import AuthoringCostV01

    c = repair_case
    e = c.e
    append_source_repair(e.root, e.model, c.repair)
    target = plan(
        e.root,
        "repair-uv",
        intent="revise_asset",
        tools=("evaluate_candidate_revision", "promote_candidate_revision"),
    )
    with e.api.detail_epoch_context(e.root, e.artifact, workflow_id="repair-uv", role="uv_only"):
        decision = service.reserve(
            e.root,
            operation_id="repair-uv",
            action="author_uv",
            target_sha256=target,
            current_source_sha256=e.model.baseline_scene.sha256,
            reason="synthetic repaired source",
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
        assert decision.source_sha256 == c.repair.source_after
        used = service.usage(service.decisions(e.root, service.load_mandate(e.root)))
        assert used["native_calls"] == e.history.reserved_usage["native_calls"] + 16
        assert used["uv_authoring"] == 1
    with pytest.raises(service.AuthoringBoundaryError, match="another source repair"):
        append_source_repair(e.root, e.model, c.repair.model_copy(update={"reason": "changed"}))
