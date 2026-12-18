"""Source checkpoint mechanics with synthetic ancestors and a real typed failed prefix."""

from datetime import UTC, datetime
from types import SimpleNamespace as NS

import pytest
from test_pre_native_recovery import pair, prefix, proof  # noqa:F401

from codex_blender_modeler.authoring_policy import detail_epoch_prenative_repair as module
from codex_blender_modeler.authoring_policy import service
from codex_blender_modeler.authoring_policy.epoch_history import EpochHistoryV01
from codex_blender_modeler.authoring_policy.models import AuthoringArtifactV01
from codex_blender_modeler.authoring_policy.supplement import SupplementSourceValidationV01


@pytest.fixture
def checkpoint(prefix, monkeypatch):  # noqa:F811
    """Mock only missing older epoch authority; keep typed failed workflow and exact file hashes."""
    p = prefix
    r = p.root
    proposal = p.write(
        "authoring_policy/detail_epochs/test/proposal.json", {"synthetic": "ancestor proposal"}
    )
    activation = p.write(
        "authoring_policy/detail_epochs/test/activation.json", {"synthetic": "activation"}
    )
    pa = service.artifact(r, proposal)
    p.policy.epoch = pa
    p.policy.source_sha256 = "a" * 64
    before = service.artifact(r, r / "analysis/scene_spec.json")
    model = NS(
        schema_version="0.5.0",
        epoch_id="test",
        history=NS(ledger_sequence=29),
        baseline_scene=before,
        proposed_source_sha256="a" * 64,
    )
    artifacts = {
        k: AuthoringArtifactV01.model_validate(v)
        for k, v in proof(p).items()
        if isinstance(v, dict)
    }
    files = {v.path: v for v in artifacts.values()}
    files[before.path] = before
    history = EpochHistoryV01(
        job_id=r.name,
        files=files,
        ledger_sequence=30,
        ledger_head_sha256=artifacts["reservation"].sha256,
        reserved_usage={"native_calls": 136, "structural_revisions": 3},
        prior_declared_consumption={},
    )
    validation = p.write(
        "source_validation.json",
        SupplementSourceValidationV01(
            source_before="a" * 64,
            source_after="b" * 64,
            passed=True,
            evidence=[artifacts["failed_attempt"]],
        ),
    )
    repair = module.DetailEpochSourceRepairV03(
        proposal=pa,
        activation=service.artifact(r, activation),
        source_before="a" * 64,
        source_after="b" * 64,
        source_validation=service.artifact(r, validation),
        history=history,
        canonical_scene=before,
        workflow_id=p.wf,
        trial_id=p.trialid,
        input_fingerprint="b" * 64,
        revision_plan=artifacts["revision_plan"],
        pre_native_proof=artifacts,
        reason="Synthetic exact pre-native input dependency completion",
        recorded_at=datetime.now(UTC).isoformat(),
    )
    from codex_blender_modeler.authoring_policy import detail_epoch_runtime as runtime
    from codex_blender_modeler.authoring_policy import epoch_history

    monkeypatch.setattr(runtime, "_activation", lambda *a: None)
    monkeypatch.setattr(module, "validate_epoch_history", lambda *a: [p.policy])
    monkeypatch.setattr(epoch_history, "make_epoch_history", lambda *a: history)
    monkeypatch.setattr(service, "source_digest", lambda: "b" * 64)
    return NS(p=p, model=model, repair=repair)


def test_exact_paid_prenative_checkpoint_preserves_history(checkpoint):
    """Preserve old bytes and bind each sequence to its source across one checkpoint."""
    c = checkpoint
    r = c.p.root
    old = {p: service.sha256_file(p) for p in r.rglob("*") if p.is_file()}
    module.append_pre_native_source_repair(r, c.model, c.repair)
    assert old == {p: service.sha256_file(p) for p in old}
    assert module.append_pre_native_source_repair(
        r, c.model, c.repair
    ).sha256 == service.sha256_file(r / module.pre_native_path(c.model))
    from codex_blender_modeler.authoring_policy.detail_epoch_source_repair import (
        decision_source,
        effective_source,
    )

    assert effective_source(r, c.model) == "b" * 64
    assert decision_source(r, c.model, 30) == "a" * 64
    assert decision_source(r, c.model, 31) == "b" * 64
    assert c.repair.history.reserved_usage["native_calls"] == 136
    # Later workflow-state changes do not rewrite the historical failed prefix.
    c.p.state_path.write_text("{}")
    assert module.validate_pre_native_repair(r, c.model, c.repair) == "b" * 64


@pytest.mark.parametrize(
    "field,value",
    [("source_before", "c" * 64), ("workflow_id", "foreign"), ("input_fingerprint", "c" * 64)],
)
def test_prenative_identity_changes_rejected(checkpoint, field, value):
    """Source, owner and exact failed-input changes never grant recovery."""
    c = checkpoint
    changed = c.repair.model_copy(update={field: value})
    with pytest.raises((ValueError, service.AuthoringBoundaryError)):
        module.append_pre_native_source_repair(c.p.root, c.model, changed)


def test_prenative_checkpoint_never_adds_budget(checkpoint):
    """A repair cannot add a native call or a new role allowance."""
    for key in ("added_native_allowance", "added_role_allowance"):
        raw = checkpoint.repair.model_dump()
        raw[key] = 1
        with pytest.raises(ValueError):
            module.DetailEpochSourceRepairV03.model_validate(raw)
